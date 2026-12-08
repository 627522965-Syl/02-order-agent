import argparse
import json
from decimal import Decimal
from pathlib import Path
import sys
from typing import Any, Iterable, Sequence

ROOT_PATH = Path(__file__).resolve().parent.parent
if str(ROOT_PATH) not in sys.path:
    sys.path.insert(0, str(ROOT_PATH))

from configs import config

DEMO_MENU_ITEMS = [
    {"id": 1, "dish_name": "宫保鸡丁", "price": Decimal("28.00"), "description": "经典川菜，鸡肉丁配花生米，酸甜微辣，口感丰富", "category": "川菜", "spice_level": 2, "flavor": "酸甜微辣", "main_ingredients": "鸡胸肉,花生米,青椒,红椒,葱段", "cooking_method": "爆炒", "is_vegetarian": 0, "allergens": "花生,可能含有麸质", "is_available": 1, "is_featured": 1},
    {"id": 2, "dish_name": "麻婆豆腐", "price": Decimal("18.00"), "description": "四川传统名菜，嫩滑豆腐配麻辣汤汁，下饭神器", "category": "川菜", "spice_level": 3, "flavor": "麻辣鲜香", "main_ingredients": "嫩豆腐,牛肉末,豆瓣酱,花椒", "cooking_method": "烧炒", "is_vegetarian": 0, "allergens": "大豆,可能含有麸质", "is_available": 1, "is_featured": 0},
    {"id": 3, "dish_name": "清炒时蔬", "price": Decimal("15.00"), "description": "新鲜时令蔬菜清炒，营养健康，口感清爽", "category": "素食", "spice_level": 0, "flavor": "清淡爽口", "main_ingredients": "时令蔬菜,蒜蓉", "cooking_method": "清炒", "is_vegetarian": 1, "allergens": "", "is_available": 1, "is_featured": 1},
    {"id": 4, "dish_name": "红烧鲈鱼", "price": Decimal("45.00"), "description": "新鲜鲈鱼红烧制作，肉质鲜美，营养丰富", "category": "鲁菜", "spice_level": 1, "flavor": "咸鲜微甜", "main_ingredients": "鲈鱼,生抽,老抽,冰糖,葱姜", "cooking_method": "红烧", "is_vegetarian": 0, "allergens": "鱼类", "is_available": 1, "is_featured": 1},
    {"id": 5, "dish_name": "蒜蓉西兰花", "price": Decimal("12.00"), "description": "新鲜西兰花配蒜蓉，营养丰富，适合减脂人群", "category": "素食", "spice_level": 0, "flavor": "蒜香清淡", "main_ingredients": "西兰花,大蒜,橄榄油", "cooking_method": "蒸炒", "is_vegetarian": 1, "allergens": "无过敏源", "is_available": 1, "is_featured": 0},
    {"id": 6, "dish_name": "酸辣土豆丝", "price": Decimal("16.00"), "description": "土豆丝爽脆，酸辣开胃", "category": "家常菜", "spice_level": 2, "flavor": "酸辣", "main_ingredients": "土豆,干辣椒,醋,青椒", "cooking_method": "快炒", "is_vegetarian": 1, "allergens": "无过敏源", "is_available": 1, "is_featured": 0},
    {"id": 7, "dish_name": "番茄牛腩", "price": Decimal("38.00"), "description": "番茄酸甜与牛腩浓香融合，汤汁浓郁", "category": "家常菜", "spice_level": 0, "flavor": "酸甜咸鲜", "main_ingredients": "牛腩,番茄,洋葱,姜", "cooking_method": "炖煮", "is_vegetarian": 0, "allergens": "无过敏源", "is_available": 1, "is_featured": 1},
    {"id": 8, "dish_name": "香菇青菜", "price": Decimal("14.00"), "description": "香菇与青菜清炒，口味清淡", "category": "素食", "spice_level": 0, "flavor": "鲜香清淡", "main_ingredients": "香菇,青菜,蒜", "cooking_method": "清炒", "is_vegetarian": 1, "allergens": "菌菇", "is_available": 1, "is_featured": 0},
]

OUTPUT_FIELDS = [
    "dish_id",
    "dish_name",
    "category",
    "price",
    "spice_level",
    "flavor",
    "main_ingredients",
    "is_vegetarian",
    "is_featured",
    "text",
]


def build_embedding_text(item: dict[str, Any]) -> str:
    fields = [
        ("菜品名称", item.get("dish_name")),
        ("菜品分类", item.get("category")),
        ("菜品描述", item.get("description")),
        ("口味", item.get("flavor")),
        ("辣度等级", item.get("spice_level")),
        ("主要食材", item.get("main_ingredients")),
        ("烹饪方式", item.get("cooking_method")),
        ("过敏信息", item.get("allergens")),
    ]
    lines = [f"{label}：{value}" for label, value in fields if value not in (None, "")]
    if str(item.get("is_vegetarian", 0)) in {"1", "True", "true"}:
        lines.append("饮食类型：素食")
    return "\n".join(lines)


def get_embeddings():
    from langchain_huggingface import HuggingFaceEmbeddings

    return HuggingFaceEmbeddings(
        model_name=config.EMBEDDING_MODEL,
        model_kwargs={"device": config.EMBEDDING_DEVICE, "trust_remote_code": True},
        encode_kwargs={"normalize_embeddings": True, "batch_size": 32},
    )


def get_milvus_client():
    from pymilvus import MilvusClient

    return MilvusClient(**config.MILVUS_CONFIG)


def as_dict(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if isinstance(value, dict):
        return dict(value)
    if hasattr(value, "to_dict"):
        converted = value.to_dict()
        return converted if isinstance(converted, dict) else {}
    if hasattr(value, "dict"):
        converted = value.dict()
        return converted if isinstance(converted, dict) else {}
    return dict(getattr(value, "__dict__", {}))


def parse_search_results(raw_results: Any) -> list[dict[str, Any]]:
    if not raw_results:
        return []
    group = raw_results[0] if isinstance(raw_results, list) and raw_results and isinstance(raw_results[0], list) else raw_results
    parsed = []
    for hit in group or []:
        hit_data = as_dict(hit)
        entity = as_dict(hit_data.get("entity"))
        if not entity:
            entity = {key: hit_data[key] for key in OUTPUT_FIELDS if key in hit_data}
        result = dict(entity)
        score = hit_data.get("distance", hit_data.get("score"))
        if score is not None:
            result["score"] = float(score)
        if "id" in hit_data and "id" not in result:
            result["id"] = hit_data["id"]
        parsed.append(result)
    return parsed


class MilvusMenuStore:
    def __init__(
        self,
        embedder: Any = None,
        client: Any = None,
        collection_name: str | None = None,
        dimension: int | None = None,
        index_type: str | None = None,
        metric_type: str | None = None,
    ):
        self.embedder = embedder or get_embeddings()
        self.client = client or get_milvus_client()
        self.collection_name = collection_name or config.MILVUS_COLLECTION
        self.dimension = dimension or config.MILVUS_DIMENSION
        self.index_type = index_type or config.MILVUS_INDEX_TYPE
        self.metric_type = metric_type or config.MILVUS_METRIC_TYPE

    def create_collection(self, recreate: bool = False) -> bool:
        from pymilvus import DataType, MilvusClient

        exists = self.client.has_collection(collection_name=self.collection_name)
        if exists and not recreate:
            return False
        if exists:
            self.client.drop_collection(collection_name=self.collection_name)

        schema = (
            MilvusClient.create_schema(auto_id=True)
            .add_field(field_name="id", datatype=DataType.INT64, is_primary=True)
            .add_field(field_name="vector", datatype=DataType.FLOAT_VECTOR, dim=self.dimension)
            .add_field(field_name="text", datatype=DataType.VARCHAR, max_length=4096)
            .add_field(field_name="dish_id", datatype=DataType.INT64)
            .add_field(field_name="dish_name", datatype=DataType.VARCHAR, max_length=100)
            .add_field(field_name="category", datatype=DataType.VARCHAR, max_length=50)
            .add_field(field_name="price", datatype=DataType.DOUBLE)
            .add_field(field_name="spice_level", datatype=DataType.INT8)
            .add_field(field_name="is_vegetarian", datatype=DataType.BOOL)
            .add_field(field_name="is_featured", datatype=DataType.BOOL)
            .add_field(field_name="is_available", datatype=DataType.BOOL)
        )
        index_params = MilvusClient.prepare_index_params()
        index_params.add_index(
            field_name="vector",
            index_type=self.index_type,
            metric_type=self.metric_type,
            params={"M": 16, "efConstruction": 200},
        )
        self.client.create_collection(
            collection_name=self.collection_name,
            schema=schema,
            index_params=index_params,
        )
        return True

    def sync_menu_items(
        self,
        items: Sequence[dict[str, Any]],
        recreate: bool = True,
        batch_size: int | None = None,
    ) -> dict[str, Any]:
        if not items:
            raise ValueError("菜单数据为空，不能写入 Milvus")

        prepared = [dict(item) for item in items]
        texts = [build_embedding_text(item) for item in prepared]
        vectors = []
        current_batch_size = batch_size or config.MILVUS_BATCH_SIZE
        for start in range(0, len(texts), current_batch_size):
            batch_vectors = self.embedder.embed_documents(texts[start:start + current_batch_size])
            vectors.extend(batch_vectors)

        dimensions = {len(vector) for vector in vectors}
        if len(dimensions) != 1:
            raise ValueError(f"向量维度不一致：{sorted(dimensions)}")
        actual_dimension = dimensions.pop()
        if actual_dimension != self.dimension:
            raise ValueError(f"向量维度 {actual_dimension} 与配置维度 {self.dimension} 不一致")

        recreated = self.create_collection(recreate=recreate)
        inserted = 0
        for start in range(0, len(prepared), current_batch_size):
            rows = []
            for item, text, vector in zip(
                prepared[start:start + current_batch_size],
                texts[start:start + current_batch_size],
                vectors[start:start + current_batch_size],
            ):
                rows.append(
                    {
                        "vector": vector,
                        "text": text,
                        "dish_id": int(item.get("id") or item.get("dish_id") or 0),
                        "dish_name": str(item.get("dish_name", "")),
                        "category": str(item.get("category", "")),
                        "price": float(item.get("price") or 0),
                        "spice_level": int(item.get("spice_level") or 0),
                        "is_vegetarian": bool(item.get("is_vegetarian", False)),
                        "is_featured": bool(item.get("is_featured", False)),
                        "is_available": bool(item.get("is_available", True)),
                    }
                )
            result = self.client.insert(collection_name=self.collection_name, data=rows)
            inserted += int(as_dict(result).get("insert_count", len(rows)))
        if hasattr(self.client, "flush"):
            self.client.flush(collection_name=self.collection_name)
        return {
            "collection": self.collection_name,
            "inserted": inserted,
            "recreated": recreated,
        }

    def search(
        self,
        query: str,
        limit: int = 5,
        available_only: bool = True,
    ) -> list[dict[str, Any]]:
        if not query.strip():
            raise ValueError("查询内容不能为空")
        query_vector = self.embedder.embed_query(query)
        kwargs = {
            "collection_name": self.collection_name,
            "data": [query_vector],
            "anns_field": "vector",
            "limit": limit,
            "output_fields": OUTPUT_FIELDS,
        }
        if available_only:
            kwargs["filter"] = "is_available == true"
        return parse_search_results(self.client.search(**kwargs))


def load_menu_items_from_mysql() -> list[dict[str, Any]]:
    import pymysql
    from pymysql.cursors import DictCursor

    query = """
        SELECT id, dish_name, price, description, category, spice_level, flavor,
               main_ingredients, cooking_method, is_vegetarian, allergens,
               is_available, is_featured
        FROM menu_items
        WHERE is_available = 1
        ORDER BY id
    """
    with pymysql.connect(**config.MYSQL_CONFIG, cursorclass=DictCursor) as connection:
        with connection.cursor() as cursor:
            cursor.execute(query)
            return [dict(row) for row in cursor.fetchall()]


def json_default(value: Any):
    if isinstance(value, Decimal):
        return float(value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def main() -> None:
    parser = argparse.ArgumentParser(description="构建并检索订餐项目 Milvus 菜单集合")
    parser.add_argument("--demo", action="store_true", help="使用内置菜单，不连接 MySQL")
    parser.add_argument("--query", default="我想吃麻辣的菜", help="语义检索内容")
    parser.add_argument("--limit", type=int, default=5, help="返回数量")
    parser.add_argument("--skip-sync", action="store_true", help="跳过数据同步，直接检索")
    parser.add_argument("--append", action="store_true", help="保留已有集合并追加数据")
    args = parser.parse_args()

    store = MilvusMenuStore()
    if not args.skip_sync:
        items = DEMO_MENU_ITEMS if args.demo else load_menu_items_from_mysql()
        result = store.sync_menu_items(items, recreate=not args.append)
        print(json.dumps(result, ensure_ascii=False, default=json_default))
    results = store.search(args.query, limit=args.limit)
    print(json.dumps(results, ensure_ascii=False, default=json_default))


if __name__ == "__main__":
    main()