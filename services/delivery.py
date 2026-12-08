import json
import math
import re
from collections.abc import Awaitable, Callable
from typing import Any

from agent.amap_tools import get_amap_mcp_tools
from configs import config

TRAVEL_MODES = {
    "1": "骑行",
    "2": "驾车",
    "3": "直线距离",
}
COORDINATE_RE = re.compile(r"(-?\d+(?:\.\d+)?)\s*[, ]\s*(-?\d+(?:\.\d+)?)")
DISTANCE_TEXT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(公里|千米|km|米|m)", re.IGNORECASE)
DURATION_TEXT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(分钟|min|小时|h|秒|s)", re.IGNORECASE)
ToolLoader = Callable[[], Awaitable[list[Any]]]


def _to_float(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return None


def _coordinate_from_text(value: str) -> tuple[float, float] | None:
    match = COORDINATE_RE.search(value)
    if not match:
        return None
    longitude = float(match.group(1))
    latitude = float(match.group(2))
    if -180 <= longitude <= 180 and -90 <= latitude <= 90:
        return longitude, latitude
    return None


def extract_coordinates(payload: Any) -> tuple[float, float] | None:
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError:
            return _coordinate_from_text(payload)
    if isinstance(payload, dict):
        longitude = first_value(payload, ("longitude", "lng", "lon", "x"))
        latitude = first_value(payload, ("latitude", "lat", "y"))
        longitude_value = _to_float(longitude)
        latitude_value = _to_float(latitude)
        if longitude_value is not None and latitude_value is not None:
            return longitude_value, latitude_value
        for key in ("location", "lnglat", "coordinates", "coordinate"):
            value = payload.get(key)
            if isinstance(value, str):
                coordinates = _coordinate_from_text(value)
                if coordinates:
                    return coordinates
        for value in payload.values():
            if isinstance(value, (dict, list, tuple, str)):
                coordinates = extract_coordinates(value)
                if coordinates:
                    return coordinates
    if isinstance(payload, (list, tuple)):
        if len(payload) >= 2:
            longitude = _to_float(payload[0])
            latitude = _to_float(payload[1])
            if longitude is not None and latitude is not None:
                return longitude, latitude
        for value in payload:
            coordinates = extract_coordinates(value)
            if coordinates:
                return coordinates
    return None


def first_value(payload: Any, keys: tuple[str, ...]) -> tuple[str, Any] | None:
    if isinstance(payload, dict):
        for key, value in payload.items():
            if str(key).lower() in keys:
                return str(key), value
        for value in payload.values():
            found = first_value(value, keys)
            if found:
                return found
    elif isinstance(payload, (list, tuple)):
        for value in payload:
            found = first_value(value, keys)
            if found:
                return found
    return None


def _distance_to_km(key: str, value: Any) -> float | None:
    if isinstance(value, str):
        match = DISTANCE_TEXT_RE.search(value)
        if match:
            number = float(match.group(1))
            unit = match.group(2).lower()
            return number if unit in {"公里", "千米", "km"} else number / 1000
    number = _to_float(value)
    if number is None:
        return None
    key_lower = key.lower()
    if "km" in key_lower or "kilometer" in key_lower:
        return number
    if "meter" in key_lower or key_lower.endswith("_m"):
        return number / 1000
    return number / 1000


def _duration_to_minutes(key: str, value: Any) -> int | None:
    if isinstance(value, str):
        match = DURATION_TEXT_RE.search(value)
        if match:
            number = float(match.group(1))
            unit = match.group(2).lower()
            if unit in {"小时", "h"}:
                return round(number * 60)
            if unit in {"秒", "s"}:
                return round(number / 60)
            return round(number)
    number = _to_float(value)
    if number is None:
        return None
    key_lower = key.lower()
    if "minute" in key_lower or "min" in key_lower:
        return round(number)
    if "hour" in key_lower:
        return round(number * 60)
    if "millisecond" in key_lower or key_lower.endswith("_ms"):
        return round(number / 60000)
    return round(number / 60)


def extract_route_metrics(payload: Any) -> tuple[float | None, int | None]:
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError:
            distance_match = DISTANCE_TEXT_RE.search(payload)
            duration_match = DURATION_TEXT_RE.search(payload)
            distance = _distance_to_km("distance", distance_match.group(0)) if distance_match else None
            duration = _duration_to_minutes("duration", duration_match.group(0)) if duration_match else None
            return distance, duration
    distance_info = first_value(payload, ("distance_km", "distancekilometers", "distance_meters", "distancemeters", "distance"))
    duration_info = first_value(payload, ("duration_minutes", "durationminutes", "duration_seconds", "durationseconds", "duration"))
    distance = _distance_to_km(distance_info[0], distance_info[1]) if distance_info else None
    duration = _duration_to_minutes(duration_info[0], duration_info[1]) if duration_info else None
    return distance, duration


def haversine_km(origin: tuple[float, float], destination: tuple[float, float]) -> float:
    longitude1, latitude1 = map(math.radians, origin)
    longitude2, latitude2 = map(math.radians, destination)
    delta_longitude = longitude2 - longitude1
    delta_latitude = latitude2 - latitude1
    value = (
        math.sin(delta_latitude / 2) ** 2
        + math.cos(latitude1) * math.cos(latitude2) * math.sin(delta_longitude / 2) ** 2
    )
    return 6371.0088 * 2 * math.asin(math.sqrt(value))


def error_response(message: str) -> dict[str, Any]:
    return {
        "success": False,
        "address": None,
        "distance_km": None,
        "duration_min": None,
        "in_range": None,
        "travel_mode": None,
        "message": message,
    }


class DeliveryService:
    def __init__(
        self,
        tool_loader: ToolLoader = get_amap_mcp_tools,
        radius_km: float | None = None,
        restaurant_address: str | None = None,
        geo_tool_name: str | None = None,
        driving_tool_name: str | None = None,
        bicycling_tool_name: str | None = None,
    ):
        self.tool_loader = tool_loader
        self.radius_km = config.DELIVERY_RADIUS_KM if radius_km is None else radius_km
        self.restaurant_address = restaurant_address or config.RESTAURANT_ADDRESS
        self.geo_tool_name = geo_tool_name or config.AMAP_GEO_TOOL
        self.driving_tool_name = driving_tool_name or config.AMAP_DRIVING_TOOL
        self.bicycling_tool_name = bicycling_tool_name or config.AMAP_BICYCLING_TOOL

    @staticmethod
    def _find_tool(tools: list[Any], name: str, fallback_terms: tuple[str, ...]) -> Any | None:
        name_lower = name.lower()
        for tool in tools:
            if str(getattr(tool, "name", "")).lower() == name_lower:
                return tool
        for tool in tools:
            tool_name = str(getattr(tool, "name", "")).lower()
            if any(term in tool_name for term in fallback_terms):
                return tool
        return None

    async def _invoke_tool(self, tool: Any, payloads: list[dict[str, Any]]) -> Any:
        last_error = None
        for payload in payloads:
            try:
                if hasattr(tool, "ainvoke"):
                    result = await tool.ainvoke(payload)
                else:
                    result = tool.invoke(payload)
                if result is not None:
                    return result
            except Exception as exc:
                last_error = exc
        if last_error:
            raise last_error
        return None

    async def _geocode(self, tool: Any, address: str) -> tuple[float, float] | None:
        result = await self._invoke_tool(
            tool,
            [
                {"address": address, "city": "上海"},
                {"address": address},
                {"addresses": address},
                {"keywords": address},
                {"query": address},
            ],
        )
        return extract_coordinates(result)

    async def _route_metrics(
        self,
        tool: Any,
        origin: tuple[float, float],
        destination: tuple[float, float],
        address: str,
        mode_label: str,
    ) -> tuple[float | None, int | None]:
        origin_text = f"{origin[0]},{origin[1]}"
        destination_text = f"{destination[0]},{destination[1]}"
        result = await self._invoke_tool(
            tool,
            [
                {"origin": origin_text, "destination": destination_text, "strategy": 0},
                {"origin": origin_text, "destination": destination_text},
                {
                    "origin_address": self.restaurant_address,
                    "destination_address": address,
                    "mode": mode_label,
                },
                {
                    "origin": self.restaurant_address,
                    "destination": address,
                    "travel_mode": mode_label,
                },
            ],
        )
        return extract_route_metrics(result)

    async def check_delivery(self, address: str, travel_mode: str = "2") -> dict[str, Any]:
        clean_address = (address or "").strip()
        mode = str(travel_mode or "2").strip()
        if not clean_address:
            return error_response("地址不能为空")
        if mode not in TRAVEL_MODES:
            return error_response("travel_mode 只支持 1（骑行）、2（驾车）或 3（直线距离）")

        try:
            tools = await self.tool_loader()
        except Exception:
            return error_response("高德地图服务调用失败，请稍后重试")
        if not tools:
            return error_response("未配置高德 MCP，无法计算配送范围")

        geo_tool = self._find_tool(tools, self.geo_tool_name, ("geo", "geocode", "地理编码"))
        if geo_tool is None:
            return error_response("高德 MCP 缺少地理编码工具")

        destination = await self._geocode(geo_tool, clean_address)
        if destination is None:
            return error_response("地址无法解析，请重新输入")
        origin = await self._geocode(geo_tool, self.restaurant_address)
        if origin is None:
            return error_response("餐厅地址无法解析，请检查高德 MCP 配置")

        mode_label = TRAVEL_MODES[mode]
        if mode == "3":
            distance_km = haversine_km(origin, destination)
            duration_min = max(1, round(distance_km / 20 * 60)) if distance_km > 0 else 0
        else:
            route_tool_name = self.bicycling_tool_name if mode == "1" else self.driving_tool_name
            fallback_terms = ("bicycling", "bicycle", "骑行") if mode == "1" else ("driving", "drive", "驾车")
            route_tool = self._find_tool(tools, route_tool_name, fallback_terms)
            if route_tool is None:
                return error_response(f"高德 MCP 缺少{mode_label}路线工具")
            try:
                distance_km, duration_min = await self._route_metrics(
                    route_tool,
                    origin,
                    destination,
                    clean_address,
                    mode_label,
                )
            except Exception:
                return error_response("高德地图路线计算失败，请稍后重试")
            if distance_km is None:
                return error_response("高德地图未返回有效距离")

        in_range = distance_km <= self.radius_km
        message = (
            "在配送范围内"
            if in_range
            else f"超出配送范围，当前配送半径为 {self.radius_km:g} 公里"
        )
        return {
            "success": True,
            "address": clean_address,
            "distance_km": round(distance_km, 2),
            "duration_min": int(duration_min or 0),
            "in_range": in_range,
            "travel_mode": mode_label,
            "message": message,
        }


_delivery_service: DeliveryService | None = None


def get_delivery_service() -> DeliveryService:
    global _delivery_service
    if _delivery_service is None:
        _delivery_service = DeliveryService()
    return _delivery_service


def reset_delivery_service() -> None:
    global _delivery_service
    _delivery_service = None