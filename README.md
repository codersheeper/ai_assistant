# 天气雷达助手框架

Python 3.11+ 的单用户离线 Agent 骨架。业务查询工具与图表渲染尚未接入。

## 目录与接口

```text
radar_agent/app/
  config.py                         Settings / LLMSettings / MemorySettings
  main.py, api.py                  CLI 与 FastAPI
  perception/                      PerceivedInput / ParsedDocument / FileInput.parse
  llm/factory.py                   build_llm / build_embeddings / check_ollama
  planning/                        Planner.run / ReActPlanner.run / system_prompt
  tools/                            ToolRegistry / ToolContext / DataStore
  memory/short_term.py              ShortTermMemory.load / append / clear
  memory/knowledge/                 KnowledgeBase contract / split_document / KnowledgeService
  agent/assistant.py                RadarAssistant.chat / ingest_file
```

## 本地启动

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
ollama pull qwen3:8b
ollama pull nomic-embed-text
python -m radar_agent.app.main
```

可通过 `uvicorn radar_agent.app.api:app --host 127.0.0.1 --port 8000` 启动 API。配置都可用 `RADAR_` 环境变量覆盖；不启用 LangSmith 追踪，不主动连接外网。

Ollama 的 `num_ctx` 显式默认为 8192。上下文太小时，模型可能静默丢掉工具定义或较早的历史；应依据本机模型与显存配置调整。

## 扩展方式

- 新增工具：在 `tools/builtin/` 加模块，定义带 Pydantic 参数模型的 LangChain `@tool`，并通过 `registry.register()` 注册；模块会在启动时自动发现。
- 新增输入类型：在 `perception/` 新增处理器并注册扩展名；扩展白名单与上传大小校验仍由 `FileInput` 统一执行。
- 切换模型：修改 `.env` 中模型名；后续接 OpenAI 兼容服务可扩展 `llm/factory.py` 的 provider 分支。
- 知识入库：先由 `FileInput.parse()` 得到 `ParsedDocument`，再交给 `KnowledgeService.ingest()`；向量库存储封装在 `LocalVectorStore` 后。

## 离线部署清单

在联网准备机上准备与目标 Python/操作系统/CPU 架构匹配的 requirements wheelhouse；导出 Ollama chat 与 embedding 模型（例如 `qwen3:8b`、`nomic-embed-text`）及其所需依赖 blob，传入隔离网络后安装 wheel 并导入模型。应用运行期间仅访问配置的 Ollama 本地地址，向量库与上传文件保存在 `data/`。

本框架暂不实现 OCR、reranker、多会话、鉴权、雷达业务查询或图表渲染。
