# 中财国际餐厅点餐 Agent 作业

本作业基于老师提供的 `day02-langchain-project` 点餐项目继续实现，补齐了 MySQL 菜品工具、Milvus 菜单向量同步与检索、预订工具、Agent 构建和 SSE 对话接口。

## 已实现内容

- 从 MySQL 读取特色菜和非素食主菜。
- 构建 Milvus Collection Schema、HNSW 索引和 768 维稠密向量字段。
- 将菜名、描述、口味、辣度、食材等信息拼接为可检索文本。
- 调用 BGE 嵌入模型生成向量并批量写入 Milvus。
- 根据用户口味进行向量相似度检索，返回菜名、价格、口味、食材和得分。
- 提供 `search_featured_dish`、`search_main_dishes`、`user_flavor_search`、`make_reservation` 四个 Agent 工具。
- 提供 FastAPI `/chat` SSE 流式接口。
- 提供不依赖 Milvus 服务和嵌入模型的单元测试。

## 项目结构

```text
作业-高飞/
├── agent/
│   ├── langchain_assistant.py
│   ├── milvus_data_sync.py
│   └── prompt/system_prompt.txt
├── api/main.py
├── configs/config.py
├── sql/menu.sql
├── tests/test_milvus_data_sync.py
├── .env.example
├── pyproject.toml
├── run.py
└── README.md
```

## 运行准备

1. 复制环境变量模板：

```powershell
Copy-Item .env.example .env
```

2. 在 `.env` 中填写模型密钥、MySQL 密码和 Milvus 连接信息。不要提交 `.env`。

3. 初始化 MySQL：

```powershell
cmd /c "mysql --default-character-set=utf8mb4 -uroot -p < sql\menu.sql"
```

4. 启动 Milvus Standalone，默认连接地址为 `http://localhost:19530`。

5. 将 BGE 中文嵌入模型放到 `models/bge-base-zh`，或在 `.env` 中修改 `EMBEDDING_MODEL`。

6. 安装依赖并同步数据：

```powershell
uv sync
uv run python -m agent.milvus_data_sync --query "我想吃麻辣的菜"
```

如果只需要验证 Milvus 流程、不连接 MySQL，可先使用内置菜单：

```powershell
uv run python -m agent.milvus_data_sync --demo --query "我想吃清淡的素食"
```

## 启动后端

```powershell
uv run python run.py
```

接口地址：

- `http://localhost:8000/docs`
- `POST http://localhost:8000/chat`

请求示例：

```json
{
  "query": "我想吃麻辣的菜，有什么推荐？",
  "session_id": "user-001"
}
```

## 测试

```powershell
python -m unittest discover -s tests -v
python -m compileall agent api configs run.py
```

单元测试使用模拟的 Milvus Client 和嵌入模型，验证 Collection 字段、索引参数、批量插入、重建集合、空数据保护和搜索结果解析。真实 Milvus 服务、MySQL 和 BGE 模型属于外部运行环境，当前代码仓库本身不内置这些服务。

## 提交说明

本目录是可独立推送到个人仓库的项目根目录。创建远端仓库后，将仓库地址提交到作业平台；不要把 `.env`、模型文件或任何密钥提交到 Git。