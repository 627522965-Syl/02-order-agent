from typing import Any

from configs import config

_mcp_tools: list[Any] | None = None


async def get_amap_mcp_tools() -> list[Any]:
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


def reset_amap_mcp_tools() -> None:
    global _mcp_tools
    _mcp_tools = None