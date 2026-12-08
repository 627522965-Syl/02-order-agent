import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_PATH = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_PATH / ".env")


def env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    return int(value) if value not in (None, "") else default


def env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    return float(value) if value not in (None, "") else default


def env_path(name: str, default: str) -> str:
    value = Path(os.getenv(name, default))
    return str(value if value.is_absolute() else ROOT_PATH / value)


MYSQL_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "port": env_int("MYSQL_PORT", 3306),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DATABASE", "menu"),
    "charset": os.getenv("MYSQL_CHARSET", "utf8mb4"),
}

MYSQL_POOL_SIZE = env_int("MYSQL_POOL_SIZE", 5)
MYSQL_MAX_OVERFLOW = env_int("MYSQL_MAX_OVERFLOW", 10)
MYSQL_POOL_RECYCLE = env_int("MYSQL_POOL_RECYCLE", 1800)

MILVUS_CONFIG = {
    "uri": os.getenv("MILVUS_URL", "http://localhost:19530"),
    "token": os.getenv("MILVUS_TOKEN", ""),
}

MILVUS_COLLECTION = os.getenv("MILVUS_COLLECTION", "menu_items")
MILVUS_DIMENSION = env_int("MILVUS_DIMENSION", 768)
MILVUS_INDEX_TYPE = os.getenv("MILVUS_INDEX_TYPE", "HNSW")
MILVUS_METRIC_TYPE = os.getenv("MILVUS_METRIC_TYPE", "IP")
MILVUS_BATCH_SIZE = env_int("MILVUS_BATCH_SIZE", 128)

EMBEDDING_MODEL = env_path("EMBEDDING_MODEL", "models/bge-base-zh")
EMBEDDING_DEVICE = os.getenv("EMBEDDING_DEVICE", "cpu")

OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL")

AMAP_MCP_URL = os.getenv("AMAP_MCP_URL", "")
AMAP_MCP_TRANSPORT = os.getenv("AMAP_MCP_TRANSPORT", "streamable-http")
AMAP_GEO_TOOL = os.getenv("AMAP_GEO_TOOL", "maps_geo")
AMAP_DRIVING_TOOL = os.getenv("AMAP_DRIVING_TOOL", "maps_direction_driving")
AMAP_BICYCLING_TOOL = os.getenv("AMAP_BICYCLING_TOOL", "maps_direction_bicycling")

RESTAURANT_NAME = os.getenv("RESTAURANT_NAME", "中财国际餐厅")
RESTAURANT_ADDRESS = os.getenv("RESTAURANT_ADDRESS", "上海黄浦区人民广场中财国际")
RESTAURANT_PHONE = os.getenv("RESTAURANT_PHONE", "021-12345678")
DELIVERY_RADIUS_KM = env_float("DELIVERY_RADIUS_KM", 5.0)

REDIS_CONFIG = {
    "host": os.getenv("REDIS_HOST", "localhost"),
    "port": env_int("REDIS_PORT", 6379),
    "db": env_int("REDIS_DB", 0),
    "password": os.getenv("REDIS_PASSWORD") or None,
    "faq_redis_namespace": os.getenv("FAQ_REDIS_NAMESPACE", "faq"),
}