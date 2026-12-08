# 中财国际餐厅点餐 Agent 作业

本作业基于老师的 `day04-langchain-project` 完成，包含菜品推荐、特色菜推荐、预订、预订显示、菜单展示、配送范围判断和到店导航，并将 MySQL 操作统一改写为 SQLAlchemy。

GitHub 仓库：https://github.com/627522965-Syl/02-order-agent

## 已实现功能

- 使用 SQLAlchemy 连接池、`text()` 和事务管理 MySQL。
- 查询完整菜单和特色菜。
- 根据口味、食材、辣度或饮食偏好进行 Milvus 语义检索。
- 通过 SQLAlchemy 写入预订单并查询预订单列表。
- 提供餐厅地址、电话和高德定位链接。
- 判断目标地址是否在默认 5 公里配送范围内。
- 支持骑行、驾车和直线距离三种配送计算模式。
- 通过 `AMAP_MCP_URL` 加载高德地图 MCP 工具。
- 提供 `POST /api/delivery` 和 Agent `check_delivery_range` 工具。
- 提供 FastAPI SSE 流式聊天接口。

## 项目结构

```text
作业-高飞/
├── agent/
│   ├── amap_tools.py
│   ├── langchain_assistant.py
│   ├── milvus_data_sync.py
│   └── prompt/system_prompt.txt
├── api/main.py
├── configs/config.py
├── services/delivery.py
├── database.py
├── sql/menu.sql
├── tests/
│   ├── test_agent_tools.py
│   ├── test_database.py
│   ├── test_delivery.py
│   └── test_milvus_data_sync.py
├── .env.example
├── pyproject.toml
├── run.py
└── README.md
```

## 配送服务逻辑

`POST /api/delivery` 的核心流程：

1. 校验 `address` 和 `travel_mode`。
2. 调用高德 MCP 地理编码工具解析餐厅和目标地址。
3. 骑行或驾车模式调用对应路线工具，获取距离和时长。
4. 直线距离模式使用 Haversine 公式计算坐标距离。
5. 将距离与 `DELIVERY_RADIUS_KM` 比较。
6. 返回是否在配送范围内以及提示信息。

`travel_mode`：

- `1`：骑行
- `2`：驾车，默认值
- `3`：直线距离

请求示例：

```json
POST /api/delivery
{
  "address": "上海市浦东新区陆家嘴环路1000号",
  "travel_mode": "2"
}
```

响应示例：

```json
{
  "success": true,
  "address": "上海市浦东新区陆家嘴环路1000号",
  "distance_km": 4.8,
  "duration_min": 16,
  "in_range": true,
  "travel_mode": "驾车",
  "message": "在配送范围内"
}
```

地址无法解析时返回：

```json
{
  "success": false,
  "message": "地址无法解析，请重新输入"
}
```

## Agent 工具

- `search_featured_dish`：查询特色菜。
- `search_main_dishes`：查询主菜。
- `user_flavor_search`：按口味进行 Milvus 语义检索。
- `make_reservation`：通过 SQLAlchemy 写入预订单。
- `get_restaurant_location`：返回餐厅位置和地图链接。
- `check_delivery_range`：判断目标地址是否在配送范围内。
- 高德 MCP 自带工具：用于地理编码、路线规划和到店导航。

## 运行准备

1. 复制环境变量模板：

```powershell
Copy-Item .env.example .env
```

2. 填写模型、MySQL、Milvus 和高德 MCP 配置，不要提交 `.env`。

3. 初始化 MySQL：

```powershell
cmd /c "mysql --default-character-set=utf8mb4 -uroot -p < sql\menu.sql"
```

4. 启动 Milvus Standalone，默认地址为 `http://localhost:19530`。

5. 将 BGE 中文嵌入模型放到 `models/bge-base-zh`，或修改 `EMBEDDING_MODEL`。

6. 安装依赖并同步菜单向量：

```powershell
uv sync
uv run python -m agent.milvus_data_sync --query "我想吃麻辣的菜"
```

## 高德 MCP 配置

```text
AMAP_MCP_URL=your_amap_mcp_url
AMAP_MCP_TRANSPORT=streamable-http
AMAP_GEO_TOOL=maps_geo
AMAP_DRIVING_TOOL=maps_direction_driving
AMAP_BICYCLING_TOOL=maps_direction_bicycling
DELIVERY_RADIUS_KM=5
```

如果 MCP 工具名称与服务端不同，可在 `.env` 中修改三个工具名称，无需改代码。

未配置 MCP 时，定位链接仍可返回，但配送距离和路线规划会明确报错，不会猜测结果。

## 启动后端

```powershell
uv run python run.py
```

主要接口：

- `GET /menu/list`
- `GET /menu/featured`
- `GET /reservation/list?limit=10`
- `GET /restaurant/location`
- `POST /api/delivery`
- `POST /chat`
- `http://localhost:8000/docs`

## 测试

```powershell
python -m unittest discover -s tests -v
python -m compileall agent api configs services tests database.py run.py
```

测试覆盖 SQLAlchemy 查询与事务、Agent 工具、Milvus Schema 与检索结果解析、配送坐标解析、路线指标解析、范围内外判断、直线距离和错误路径。

真实 MySQL、Milvus、BGE、LLM 和高德 MCP 属于外部运行环境。仓库不会包含密钥，上传前应检查 `.env` 和敏感文件未被跟踪。