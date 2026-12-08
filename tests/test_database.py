import unittest
from datetime import datetime
from decimal import Decimal

from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

from database import Database, build_mysql_url


class DatabaseTest(unittest.TestCase):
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
                    CREATE TABLE reservation_order (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        num_people INTEGER NOT NULL,
                        num_children INTEGER NOT NULL,
                        arrival_time TEXT NOT NULL,
                        seat_preference TEXT,
                        main_dish_preference TEXT,
                        other_comments TEXT,
                        created_at TEXT
                    )
                    """
                )
            )
        self.database = Database(self.engine)

    def tearDown(self):
        self.database.dispose()

    def test_execute_insert_and_fetch_all_share_sqlalchemy_engine(self):
        inserted = self.database.execute_insert(
            """
            INSERT INTO reservation_order
            (num_people, num_children, arrival_time, seat_preference,
             main_dish_preference, other_comments, created_at)
            VALUES
            (:num_people, :num_children, :arrival_time, :seat_preference,
             :main_dish_preference, :other_comments, :created_at)
            """,
            {
                "num_people": 4,
                "num_children": 1,
                "arrival_time": "2026-12-11 18:30",
                "seat_preference": "靠窗",
                "main_dish_preference": "微辣",
                "other_comments": "需要儿童座椅",
                "created_at": "2026-12-08 15:00:00",
            },
        )
        self.assertEqual(inserted["rowcount"], 1)
        self.assertEqual(inserted["lastrowid"], 1)

        rows = self.database.fetch_all(
            """
            SELECT id, num_people, num_children, arrival_time,
                   seat_preference, main_dish_preference, other_comments
            FROM reservation_order
            WHERE num_people = :num_people
            """,
            {"num_people": 4},
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["seat_preference"], "靠窗")
        self.assertEqual(rows[0]["other_comments"], "需要儿童座椅")

    def test_fetch_all_returns_empty_list(self):
        rows = self.database.fetch_all("SELECT * FROM reservation_order")
        self.assertEqual(rows, [])

    def test_build_mysql_url_handles_special_password_characters(self):
        url = build_mysql_url(
            {
                "host": "localhost",
                "port": 3306,
                "user": "root",
                "password": "p@ss:word/with?chars",
                "database": "menu",
                "charset": "utf8mb4",
            }
        )
        self.assertEqual(url.username, "root")
        self.assertEqual(url.password, "p@ss:word/with?chars")
        self.assertEqual(url.database, "menu")
        self.assertEqual(url.query["charset"], "utf8mb4")


if __name__ == "__main__":
    unittest.main()