# 中财国际餐厅点餐 Agent 作业

本作业基于老师的 `day04-langchain-project` 继续实现，并按作业要求将 MySQL 操作改写为 SQLAlchemy。项目包含菜品推荐、预订、导航、Milvus 向量检索和 FastAPI 接口。

GitHub 仓库：https://github.com/627522965-Syl/02-order-agent

## 已实现内容

- 使用 SQLAlchemy `create_engine` 和连接池管理 MySQL 连接。
- 使用 SQLAlchemy `text()`、`Connection` 和 `engine.begin()` 完成查询与事务写入。
- 查询特色菜、非素食主菜和完整菜单。
- 通过 BGE 嵌入模型生成菜品向量，写入 Milvus HNSW 索引。
- 根据口味、食材、辣度和饮食偏好进行 Milvus 语义检索。
- 提供 `search_featured_dish`、`search_main_dishes`、`user_flavor_search`、`get_restaurant_location`、`make_reservation` 五个本地 Agent 工具。
- 支持通过 `AMAP_MCP_URL` 加载高德地图 MCP 工具，执行路线规划。
- 提供预订单查询、菜单查询、餐厅定位和 SSE 流式聊天接口。
- 使用模拟数据库、模拟 Milvus Client 和真实 SQLAlchemy API 完成自动化测试。

## 项目结构

```text
作业-高飞/
├── agent/
│   ├── langchain_assistant.py
│   ├── milvus_data_sync.py
│   └── prompt/system_prompt.txt
├── api/main.py
├── configs/config.py
├── database.py
├── sql/menu.sql
├── tests/
│   ├── test_database.py
│   └── test_milvus_data_sync.py
├── .env.example
├── pyproject.toml
├── run.py
└── README.md
```

## SQLAlchemy 数据层

`database.py` 负责：

- 使用 `URL.create` 安全构造 MySQL 连接地址，避免密码中的特殊字符破坏 URL。
- 使用 `create_engine` 创建带连接池、`pool_pre_ping` 和 `pool_recycle` 的 Engine。
- 使用 `fetch_all` 执行 SELECT，并通过 `.mappings()` 返回字典。
- 使用 `execute_insert` 在 `engine.begin()` 事务中执行 INSERT。
- 统一转换 `Decimal`、`datetime` 和 `date`，确保工具及 API 返回可序列化数据。

## 运行准备

1. 复制环境变量模板：

```powershell
Copy-Item .env.example .env
```

2. 在 `.env` 中填写模型密钥、MySQL 密码、Milvus 地址和高德 MCP 地址。不要提交 `.env`。

3. 初始化 MySQL：

```powershell
cmd /c "mysql --default-character-set=utf8mb4 -uroot -p < sql\menu.sql"
```

4. 启动 Milvus Standalone，默认地址为 `http://localhost:19530`。

5. 将 BGE 中文嵌入模型放到 `models/bge-base-zh`，或在 `.env` 中修改 `EMBEDDING_MODEL`。

6. 安装依赖并同步菜单向量：

```powershell
uv sync
uv run python -m agent.milvus_data_sync --query "我想吃麻辣的菜"
```

无需 MySQL 的内置菜单演示：

```powershell
uv run python -m agent.milvus_data_sync --demo --query "我想吃清淡的素食"
```

## 导航配置

在 `.env` 中配置高德地图 MCP：

```text
AMAP_MCP_URL=your_amap_mcp_url
AMAP_MCP_TRANSPORT=streamable-http
```

未配置 MCP 时，Agent 仍可返回餐厅地址和高德定位链接，但不会编造路线规划结果。

## 启动后端

```powershell
uv run python run.py
```

接口地址：

- `http://localhost:8000/docs`
- `GET /menu/list`
- `GET /reservation/list?limit=10`
- `GET /restaurant/location`
- `POST /chat`

聊天请求示例：

```json
{
  "query": "我喜欢吃麻辣的菜，推荐一下；再告诉我从中山公园怎么过去。",
  "session_id": "user-001"
}
```

## 测试

```powershell
python -m unittest discover -s tests -v
python -m compileall agent api configs tests database.py run.py
```

- `test_database.py` 使用 SQLite 和真实 SQLAlchemy Engine 验证查询、事务写入和数据库 URL 构造。
- `test_milvus_data_sync.py` 使用模拟 Milvus Client 验证 Schema、索引、批量写入和搜索结果解析。

真实 MySQL、Milvus、BGE 模型、LLM 和高德 MCP 属于外部运行环境。仓库不会包含密钥；提交前应检查 `.env` 是否被忽略。