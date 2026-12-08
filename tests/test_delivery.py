import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from api import main as api_main
from services.delivery import (
    DeliveryService,
    extract_coordinates,
    extract_route_metrics,
    haversine_km,
)


class FakeAmapTool:
    def __init__(self, name, route_result=None):
        self.name = name
        self.route_result = route_result or {
            "route": {
                "paths": [
                    {
                        "distance": 4800,
                        "duration": 960,
                    }
                ]
            }
        }
        self.calls = []

    async def ainvoke(self, payload):
        self.calls.append(payload)
        if self.name == "maps_geo":
            address = str(payload.get("address", ""))
            if "不存在" in address:
                return {"geocodes": []}
            if "中财国际" in address:
                return {"geocodes": [{"location": "121.4737,31.2304"}]}
            return {"geocodes": [{"location": "121.5000,31.2300"}]}
        return self.route_result


class DeliveryServiceTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.geo_tool = FakeAmapTool("maps_geo")
        self.driving_tool = FakeAmapTool("maps_direction_driving")

        async def loader():
            return [self.geo_tool, self.driving_tool]

        self.service = DeliveryService(
            tool_loader=loader,
            radius_km=5,
            restaurant_address="上海黄浦区人民广场中财国际",
        )

    async def test_driving_delivery_within_range(self):
        result = await self.service.check_delivery("上海市浦东新区陆家嘴", "2")
        self.assertTrue(result["success"])
        self.assertEqual(result["distance_km"], 4.8)
        self.assertEqual(result["duration_min"], 16)
        self.assertTrue(result["in_range"])
        self.assertEqual(result["travel_mode"], "驾车")
        self.assertEqual(result["message"], "在配送范围内")

    async def test_driving_delivery_out_of_range(self):
        self.driving_tool.route_result = {
            "route": {"paths": [{"distance": 6200, "duration": 1200}]}
        }
        result = await self.service.check_delivery("上海市浦东新区陆家嘴", "2")
        self.assertTrue(result["success"])
        self.assertFalse(result["in_range"])
        self.assertIn("超出配送范围", result["message"])

    async def test_straight_line_uses_haversine(self):
        result = await self.service.check_delivery("上海市浦东新区陆家嘴", "3")
        self.assertTrue(result["success"])
        self.assertEqual(result["travel_mode"], "直线距离")
        self.assertGreater(result["distance_km"], 0)

    async def test_unresolvable_address_returns_required_error(self):
        result = await self.service.check_delivery("不存在地址", "2")
        self.assertFalse(result["success"])
        self.assertEqual(result["message"], "地址无法解析，请重新输入")

    async def test_invalid_travel_mode_is_rejected(self):
        result = await self.service.check_delivery("上海市浦东新区陆家嘴", "9")
        self.assertFalse(result["success"])
        self.assertIn("travel_mode", result["message"])

    async def test_missing_mcp_tools_returns_error(self):
        async def empty_loader():
            return []

        service = DeliveryService(tool_loader=empty_loader)
        result = await service.check_delivery("上海市浦东新区陆家嘴", "2")
        self.assertFalse(result["success"])
        self.assertIn("未配置高德 MCP", result["message"])


class DeliveryParsingTest(unittest.TestCase):
    def test_extract_coordinates_from_nested_geocode_result(self):
        coordinates = extract_coordinates(
            {"geocodes": [{"location": "121.5000,31.2300"}]}
        )
        self.assertEqual(coordinates, (121.5, 31.23))

    def test_extract_route_metrics_from_nested_route_result(self):
        distance, duration = extract_route_metrics(
            {"route": {"paths": [{"distance": 4800, "duration": 960}]}}
        )
        self.assertEqual(distance, 4.8)
        self.assertEqual(duration, 16)

    def test_haversine_returns_zero_for_same_point(self):
        self.assertEqual(haversine_km((121.5, 31.2), (121.5, 31.2)), 0.0)


class DeliveryApiTest(unittest.TestCase):
    def test_error_response_excludes_null_fields(self):
        class ErrorDeliveryService:
            async def check_delivery(self, address, travel_mode="2"):
                return {
                    "success": False,
                    "message": "地址无法解析，请重新输入",
                    "address": None,
                    "distance_km": None,
                    "duration_min": None,
                    "in_range": None,
                    "travel_mode": None,
                }

        with patch.object(api_main, "get_delivery_service", lambda: ErrorDeliveryService()):
            response = TestClient(api_main.app).post(
                "/api/delivery",
                json={"address": "不存在地址", "travel_mode": "2"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"success": False, "message": "地址无法解析，请重新输入"},
        )

if __name__ == "__main__":
    unittest.main()