import sys
import types
import unittest

from agent.milvus_data_sync import (
    MilvusMenuStore,
    OUTPUT_FIELDS,
    build_embedding_text,
    parse_search_results,
)


class FakeEmbedder:
    def __init__(self, dimension=3):
        self.dimension = dimension
        self.document_calls = []

    def embed_documents(self, texts):
        self.document_calls.append(list(texts))
        return [[1.0, float(index), 0.5] for index, _ in enumerate(texts)]

    def embed_query(self, query):
        return [1.0, 0.0, 0.5]


class FakeSchema:
    def __init__(self):
        self.fields = []

    def add_field(self, **kwargs):
        self.fields.append(kwargs)
        return self


class FakeIndexParams:
    def __init__(self):
        self.indexes = []

    def add_index(self, **kwargs):
        self.indexes.append(kwargs)


class FakeMilvusClient:
    instances = []

    def __init__(self):
        self.collections = set()
        self.inserted_rows = []
        self.created_schemas = []
        self.created_indexes = []
        self.dropped = []
        self.flushed = []
        self.search_response = [
            [
                {
                    "distance": 0.91,
                    "entity": {
                        "dish_id": 2,
                        "dish_name": "麻婆豆腐",
                        "category": "川菜",
                        "price": 18.0,
                        "spice_level": 3,
                        "flavor": "麻辣鲜香",
                        "main_ingredients": "嫩豆腐,牛肉末,豆瓣酱,花椒",
                        "is_vegetarian": False,
                        "is_featured": False,
                        "text": "菜品名称：麻婆豆腐",
                    },
                }
            ]
        ]
        FakeMilvusClient.instances.append(self)

    @staticmethod
    def create_schema(auto_id=True):
        schema = FakeSchema()
        schema.auto_id = auto_id
        return schema

    @staticmethod
    def prepare_index_params():
        return FakeIndexParams()

    def has_collection(self, collection_name):
        return collection_name in self.collections

    def drop_collection(self, collection_name):
        self.dropped.append(collection_name)
        self.collections.discard(collection_name)

    def create_collection(self, collection_name, schema, index_params):
        self.collections.add(collection_name)
        self.created_schemas.append(schema)
        self.created_indexes.append(index_params)

    def insert(self, collection_name, data):
        self.inserted_rows.extend(data)
        return {"insert_count": len(data)}

    def flush(self, collection_name):
        self.flushed.append(collection_name)

    def search(self, **kwargs):
        self.last_search = kwargs
        return self.search_response


class MilvusMenuStoreTest(unittest.TestCase):
    def setUp(self):
        self.original_pymilvus = sys.modules.get("pymilvus")
        sys.modules["pymilvus"] = types.SimpleNamespace(
            MilvusClient=FakeMilvusClient,
            DataType=types.SimpleNamespace(
                INT64="INT64",
                FLOAT_VECTOR="FLOAT_VECTOR",
                VARCHAR="VARCHAR",
                DOUBLE="DOUBLE",
                INT8="INT8",
                BOOL="BOOL",
            ),
        )
        self.client = FakeMilvusClient()
        self.embedder = FakeEmbedder()
        self.store = MilvusMenuStore(
            embedder=self.embedder,
            client=self.client,
            collection_name="test_menu",
            dimension=3,
            index_type="HNSW",
            metric_type="IP",
        )

    def tearDown(self):
        if self.original_pymilvus is None:
            sys.modules.pop("pymilvus", None)
        else:
            sys.modules["pymilvus"] = self.original_pymilvus

    def test_build_embedding_text_contains_searchable_fields(self):
        text = build_embedding_text(
            {
                "dish_name": "麻婆豆腐",
                "category": "川菜",
                "description": "麻辣下饭",
                "flavor": "麻辣鲜香",
                "spice_level": 3,
                "main_ingredients": "豆腐,花椒",
                "cooking_method": "烧炒",
                "is_vegetarian": 0,
            }
        )
        self.assertIn("菜品名称：麻婆豆腐", text)
        self.assertIn("口味：麻辣鲜香", text)
        self.assertIn("主要食材：豆腐,花椒", text)
        self.assertNotIn("饮食类型：素食", text)

    def test_sync_creates_schema_and_inserts_rows(self):
        result = self.store.sync_menu_items(
            [
                {"id": 1, "dish_name": "宫保鸡丁", "price": 28, "category": "川菜", "spice_level": 2, "flavor": "酸甜微辣", "is_available": 1},
                {"id": 2, "dish_name": "麻婆豆腐", "price": 18, "category": "川菜", "spice_level": 3, "flavor": "麻辣鲜香", "is_available": 1},
            ]
        )
        self.assertEqual(result["inserted"], 2)
        self.assertEqual(len(self.client.created_schemas), 1)
        self.assertEqual(len(self.client.created_schemas[0].fields), 11)
        self.assertEqual(self.client.created_indexes[0].indexes[0]["metric_type"], "IP")
        self.assertEqual(self.client.inserted_rows[0]["dish_name"], "宫保鸡丁")
        self.assertTrue(self.client.inserted_rows[1]["is_available"])

    def test_sync_recreates_existing_collection(self):
        self.client.collections.add("test_menu")
        result = self.store.sync_menu_items(
            [{"id": 1, "dish_name": "清炒时蔬", "price": 15, "category": "素食", "is_vegetarian": 1}],
            recreate=True,
        )
        self.assertTrue(result["recreated"])
        self.assertEqual(self.client.dropped, ["test_menu"])

    def test_empty_menu_is_rejected_before_dropping_collection(self):
        self.client.collections.add("test_menu")
        with self.assertRaisesRegex(ValueError, "菜单数据为空"):
            self.store.sync_menu_items([])
        self.assertEqual(self.client.dropped, [])

    def test_search_uses_normalized_query_and_parses_score(self):
        results = self.store.search("我想吃麻辣的菜", limit=3)
        self.assertEqual(self.client.last_search["data"], [[1.0, 0.0, 0.5]])
        self.assertEqual(self.client.last_search["limit"], 3)
        self.assertEqual(self.client.last_search["filter"], "is_available == true")
        self.assertEqual(self.client.last_search["output_fields"], OUTPUT_FIELDS)
        self.assertEqual(results[0]["dish_name"], "麻婆豆腐")
        self.assertEqual(results[0]["score"], 0.91)

    def test_parse_search_results_handles_empty_response(self):
        self.assertEqual(parse_search_results(None), [])
        self.assertEqual(parse_search_results([]), [])


if __name__ == "__main__":
    unittest.main()