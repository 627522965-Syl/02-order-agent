import unittest
from unittest.mock import patch

from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

from agent import langchain_assistant
from database import Database


class AgentToolsTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    """
                    CREATE TABLE menu_items (
                        id INTEGER PRIMARY KEY,
                        dish_name TEXT NOT NULL,
                        price REAL NOT NULL,
                        description TEXT,
                        category TEXT NOT NULL,
                        spice_level INTEGER,
                        flavor TEXT,
                        main_ingredients TEXT,
                        cooking_method TEXT,
                        is_vegetarian INTEGER,
                        allergens TEXT,
                        is_featured INTEGER,
                        is_available INTEGER
                    )
                    """
                )
            )
            connection.execute(
                text(
                    """
                    INSERT INTO menu_items
                    (id, dish_name, price, description, category, spice_level,
                     flavor, main_ingredients, cooking_method, is_vegetarian,
                     allergens, is_featured, is_available)
                    VALUES
                    (1, '宫保鸡丁', 28.0, '酸甜微辣', '川菜', 2,
                     '酸甜微辣', '鸡胸肉,花生米', '爆炒', 0,
                     '花生', 1, 1),
                    (2, '麻婆豆腐', 18.0, '麻辣鲜香', '川菜', 3,
                     '麻辣鲜香', '豆腐,花椒', '烧炒', 0,
                     '大豆', 0, 1)
                    """
                )
            )
            connection.execute(
                text(
                    """
                    CREATE TABLE reservation_order (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        num_people INTEGER NOT NULL,
                        num_children INTEGER,
                        arrival_time TEXT NOT NULL,
                        seat_preference TEXT,
                        main_dish_preference TEXT,
                        other_comments TEXT
                    )
                    """
                )
            )
        self.database = Database(self.engine)

    def tearDown(self):
        self.database.dispose()

    def test_featured_dish_uses_sqlalchemy_database(self):
        with patch.object(langchain_assistant, "database", self.database):
            rows = langchain_assistant.search_featured_dish.invoke({})
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["dish_name"], "宫保鸡丁")
        self.assertEqual(rows[0]["price"], 28.0)

    def test_main_dishes_uses_sqlalchemy_database(self):
        with patch.object(langchain_assistant, "database", self.database):
            rows = langchain_assistant.search_main_dishes.invoke({})
        self.assertEqual([row["dish_name"] for row in rows], ["宫保鸡丁", "麻婆豆腐"])

    def test_reservation_tool_writes_with_sqlalchemy_transaction(self):
        with patch.object(langchain_assistant, "database", self.database):
            result = langchain_assistant.make_reservation.invoke(
                {
                    "num_people": 4,
                    "num_children": 1,
                    "arrival_time": "2030-01-01 18:30",
                    "seat_preference": "靠窗",
                    "main_dish_preference": "微辣",
                    "other_comments": "需要儿童座椅",
                }
            )
        self.assertTrue(result["success"])
        rows = self.database.fetch_all("SELECT * FROM reservation_order")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["seat_preference"], "靠窗")
        self.assertEqual(rows[0]["num_people"], 4)


if __name__ == "__main__":
    unittest.main()