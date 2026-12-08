import json
import os
from datetime import datetime
from pathlib import Path
import sys
from typing import Any
from urllib.parse import quote

ROOT_PATH = Path(__file__).resolve().parent.parent
if str(ROOT_PATH) not in sys.path:
    sys.path.insert(0, str(ROOT_PATH))

from dotenv import load_dotenv
from langchain.tools import tool
from pydantic import BaseModel, Field

from agent.milvus_data_sync import MilvusMenuStore
from configs import config
from database import database, mysql_connection

load_dotenv(ROOT_PATH / ".env")
agent = None
_mcp_tools = None

RESTAURANT = {
    "name": "中财国际餐厅",
    "address": "上海黄浦区人民广场中财国际",
    "phone": "021-12345678",
}


@tool
def search_featured_dish() -> list[dict[str, Any]]:
    """使用 SQLAlchemy 查询餐厅当前供应的特色菜。"""
    return database.fetch_all(
        """
        SELECT id, dish_name, price, description, category, spice_level,
               flavor, main_ingredients, cooking_method, is_vegetarian,
               allergens, is_featured, is_available
        FROM menu_items
        WHERE is_featured = :is_featured AND is_available = :is_available
        ORDER BY id
        """,
        {"is_featured": 1, "is_available": 1},
    )


@tool
def search_main_dishes() -> list[dict[str, Any]]:
    """使用 SQLAlchemy 查询餐厅当前供应的非素食主菜。"""
    return database.fetch_all(
        """
        SELECT id, dish_name, price, description, category, spice_level,
               flavor, main_ingredients, cooking_method, is_vegetarian,
               allergens, is_featured, is_available
        FROM menu_items
        WHERE is_available = :is_available AND is_vegetarian = :is_vegetarian
        ORDER BY is_featured DESC, id
        """,
        {"is_available": 1, "is_vegetarian": 0},
    )


@tool
def user_flavor_search(user_query: str) -> list[dict[str, Any]]:
    """根据用户口味、食材、辣度或饮食偏好检索相似菜品。"""
    store = MilvusMenuStore()
    return store.search(user_query, limit=5)


def restaurant_location_data() -> dict[str, str]:
    address = RESTAURANT["address"]
    marker_url = (
        "https://uri.amap.com/marker"
        f"?name={quote(RESTAURANT['name'])}&address={quote(address)}"
    )
    return {
        **RESTAURANT,
        "map_url": marker_url,
    }


@tool
def get_restaurant_location() -> dict[str, str]:
    """返回餐厅名称、地址、电话和高德地图定位链接。"""
    return restaurant_location_data()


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
    """在用户确认全部预订信息后，通过 SQLAlchemy 事务写入预订单。"""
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

    result = database.execute_insert(
        """
        INSERT INTO reservation_order
        (num_people, num_children, arrival_time, seat_preference,
         main_dish_preference, other_comments)
        VALUES
        (:num_people, :num_children, :arrival_time, :seat_preference,
         :main_dish_preference, :other_comments)
        """,
        {
            "num_people": num_people,
            "num_children": num_children,
            "arrival_time": parsed_time,
            "seat_preference": seat_preference,
            "main_dish_preference": main_dish_preference,
            "other_comments": other_comments,
        },
    )
    return {
        "success": True,
        "reservation_id": result["lastrowid"],
        "arrival_time": parsed_time.strftime("%Y-%m-%d %H:%M"),
        "message": "预订信息已通过 SQLAlchemy 写入数据库。",
    }


async def get_amap_mcp_tools():
    global _mcp_tools
    if not config.AMAP_MCP_URL:
        return []
    if _mcp_tools is None:
        from langchain_mcp_adapters.client import MultiServerMCPClient

        client = MultiServerMCPClient(
            {
                "amap_map": {
                    "transport": config.AMAP_MCP_TRANSPORT,
                    "url": config.AMAP_MCP_URL,
                }
            }
        )
        _mcp_tools = await client.get_tools()
    return _mcp_tools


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
    tools = [
        search_featured_dish,
        search_main_dishes,
        user_flavor_search,
        get_restaurant_location,
        make_reservation,
    ]
    tools.extend(await get_amap_mcp_tools())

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
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    time_prompt = {
        "role": "system",
        "content": f"当前时间为：{current_time}。预订时间不得早于当前时间。",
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
    print(json.dumps(result, ensure_ascii=False))