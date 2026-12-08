import json
import os
from datetime import datetime
from decimal import Decimal
from pathlib import Path
import sys
from typing import Any

ROOT_PATH = Path(__file__).resolve().parent.parent
if str(ROOT_PATH) not in sys.path:
    sys.path.insert(0, str(ROOT_PATH))

import pymysql
from dotenv import load_dotenv
from langchain.tools import tool
from pydantic import BaseModel, Field
from pymysql.cursors import DictCursor

from agent.milvus_data_sync import MilvusMenuStore
from configs import config

load_dotenv(ROOT_PATH / ".env")
agent = None


def normalize_value(value: Any):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return value


def normalize_row(row: dict[str, Any]) -> dict[str, Any]:
    return {key: normalize_value(value) for key, value in row.items()}


def mysql_connection():
    return pymysql.connect(**config.MYSQL_CONFIG, cursorclass=DictCursor)


@tool
def search_featured_dish() -> list[dict[str, Any]]:
    """搜索餐厅当前供应的特色菜。"""
    query = """
        SELECT id, dish_name, price, description, category, spice_level,
               flavor, main_ingredients, cooking_method, is_vegetarian, allergens
        FROM menu_items
        WHERE is_featured = 1 AND is_available = 1
        ORDER BY id
    """
    with mysql_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query)
            return [normalize_row(row) for row in cursor.fetchall()]


@tool
def search_main_dishes() -> list[dict[str, Any]]:
    """搜索餐厅当前供应的非素食主菜。"""
    query = """
        SELECT id, dish_name, price, description, category, spice_level,
               flavor, main_ingredients, cooking_method, is_vegetarian, allergens
        FROM menu_items
        WHERE is_available = 1 AND is_vegetarian = 0
        ORDER BY is_featured DESC, id
    """
    with mysql_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(query)
            return [normalize_row(row) for row in cursor.fetchall()]


@tool
def user_flavor_search(user_query: str) -> list[dict[str, Any]]:
    """根据用户的口味、食材、辣度或饮食偏好检索相似菜品。"""
    store = MilvusMenuStore()
    return store.search(user_query, limit=5)


class ReservationToolArgsInfo(BaseModel):
    num_people: int = Field(description="预约总人数，必须大于 0")
    num_children: int = Field(default=0, description="0-2 岁儿童人数，没有则为 0")
    arrival_time: str = Field(description="到达时间，格式为 YYYY-MM-DD HH:MM")
    seat_preference: str = Field(default="", description="座位偏好，没有则为空字符串")
    main_dish_preference: str = Field(default="", description="主菜偏好，没有则为空字符串")
    other_comments: str = Field(default="", description="其他备注，没有则为空字符串")


@tool(args_schema=ReservationToolArgsInfo)
def make_reservation(
    num_people: int,
    num_children: int,
    arrival_time: str,
    seat_preference: str,
    main_dish_preference: str,
    other_comments: str,
) -> dict[str, Any]:
    """在用户确认全部预订信息后写入预订单。"""
    if num_people <= 0:
        raise ValueError("预约总人数必须大于 0")
    if num_children < 0 or num_children > num_people:
        raise ValueError("儿童人数必须在 0 到总人数之间")

    parsed_time = None
    for pattern in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H"):
        try:
            parsed_time = datetime.strptime(arrival_time, pattern)
            break
        except ValueError:
            continue
    if parsed_time is None:
        raise ValueError("到达时间格式必须是 YYYY-MM-DD HH:MM")
    if parsed_time <= datetime.now():
        raise ValueError("到达时间必须晚于当前时间")

    query = """
        INSERT INTO reservation_order
        (num_people, num_children, arrival_time, seat_preference,
         main_dish_preference, other_comments)
        VALUES (%s, %s, %s, %s, %s, %s)
    """
    with mysql_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                query,
                (
                    num_people,
                    num_children,
                    parsed_time,
                    seat_preference,
                    main_dish_preference,
                    other_comments,
                ),
            )
            reservation_id = cursor.lastrowid
        connection.commit()
    return {
        "success": True,
        "reservation_id": reservation_id,
        "arrival_time": parsed_time.strftime("%Y-%m-%d %H:%M"),
        "message": "预订信息已写入数据库，请再次向用户确认预订编号和到店时间。",
    }


async def get_agent():
    global agent
    if agent is not None:
        return agent

    from langchain.agents import create_agent
    from langchain.chat_models import init_chat_model
    from langgraph.checkpoint.memory import InMemorySaver

    model_kwargs = {"model": config.OPENAI_MODEL}
    if config.OPENAI_BASE_URL:
        model_kwargs["base_url"] = config.OPENAI_BASE_URL
    model = init_chat_model(**model_kwargs)

    system_prompt = (ROOT_PATH / "agent" / "prompt" / "system_prompt.txt").read_text(encoding="utf-8")
    tools = [search_featured_dish, search_main_dishes, user_flavor_search, make_reservation]

    mcp_url = os.getenv("AMAP_MCP_URL")
    if mcp_url:
        from langchain_mcp_adapters.client import MultiServerMCPClient

        mcp_client = MultiServerMCPClient(
            {
                "amap_map": {
                    "transport": "sse",
                    "url": mcp_url,
                }
            }
        )
        tools.extend(await mcp_client.get_tools())

    agent = create_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
        checkpointer=InMemorySaver(),
    )
    return agent


def content_to_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("text"):
                parts.append(str(block["text"]))
        return "".join(parts)
    return str(content or "")


async def assistant_query(user_query: str, thread_id: str = "session_001"):
    from langchain_core.messages import ToolMessage

    current_agent = await get_agent()
    current_date = datetime.now().strftime("%Y-%m-%d")
    time_prompt = {
        "role": "system",
        "content": f"当前日期为：{current_date}。预订时间不得早于当前时间。",
    }
    run_config = {"configurable": {"thread_id": thread_id}}
    async for chunk in current_agent.astream(
        {"messages": [time_prompt, {"role": "user", "content": user_query}]},
        config=run_config,
        stream_mode="messages",
    ):
        message = chunk[0]
        if isinstance(message, ToolMessage):
            continue
        text = content_to_text(message.content)
        if text:
            payload = {"type": "token", "content": text}
            yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


if __name__ == "__main__":
    result = user_flavor_search.invoke({"user_query": "我想吃麻辣的菜"})
    print(json.dumps(result, ensure_ascii=False, default=normalize_value))