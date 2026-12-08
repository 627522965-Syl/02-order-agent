from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, URL

from configs import config


def normalize_db_value(value: Any):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    return value


def build_mysql_url(mysql_config: Mapping[str, Any] | None = None) -> URL:
    settings = dict(mysql_config or config.MYSQL_CONFIG)
    return URL.create(
        drivername="mysql+pymysql",
        username=settings.get("user"),
        password=settings.get("password") or None,
        host=settings.get("host"),
        port=int(settings.get("port", 3306)),
        database=settings.get("database"),
        query={"charset": settings.get("charset", "utf8mb4")},
    )


def create_mysql_engine(mysql_config: Mapping[str, Any] | None = None) -> Engine:
    return create_engine(
        build_mysql_url(mysql_config),
        pool_pre_ping=True,
        pool_recycle=config.MYSQL_POOL_RECYCLE,
        pool_size=config.MYSQL_POOL_SIZE,
        max_overflow=config.MYSQL_MAX_OVERFLOW,
    )


class Database:
    def __init__(self, engine: Engine | None = None):
        self._engine = engine

    @property
    def engine(self) -> Engine:
        if self._engine is None:
            self._engine = create_mysql_engine()
        return self._engine

    def fetch_all(
        self,
        statement: str,
        params: Mapping[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        with self.engine.connect() as connection:
            rows = connection.execute(text(statement), dict(params or {})).mappings().all()
        return [
            {key: normalize_db_value(value) for key, value in row.items()}
            for row in rows
        ]

    def execute_insert(
        self,
        statement: str,
        params: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        with self.engine.begin() as connection:
            result = connection.execute(text(statement), dict(params or {}))
            return {
                "rowcount": result.rowcount,
                "lastrowid": result.lastrowid,
            }

    def dispose(self) -> None:
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None


database = Database()


def mysql_connection():
    return database.engine.connect()