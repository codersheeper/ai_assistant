# 任务：搭建「天气雷达助手」Agent 的通用框架（仅框架，暂不含雷达业务工具）

## 一、项目背景
我在为双偏振天气雷达显示系统开发一个 AI 助手，职责是：解释（专业概念与系统用法）、执行查询任务、生成统计图表。
本次搭建**可扩展的通用 Agent 框架**，包含知识库（文件入库与检索）。具体雷达业务工具、图表渲染后续由我逐步接入。
运行环境为**内网离线**，大模型与 embedding 模型均由本机 Ollama 提供。

## 二、技术约束
- Python 3.11+，全量类型注解，pydantic v2 做数据模型与配置
- LLM 层使用 LangChain（langchain-ollama）；规划层使用 ReAct 模式
- 依赖精简，写入 requirements.txt 并固定版本；动手前先查看将安装版本的官方文档，不要凭记忆使用 API，不要使用已废弃的接口
- 不得产生任何外网调用或遥测（关闭 LangSmith 等追踪），所有地址、模型名、路径走配置
- 依赖需能离线安装：不要选择运行时需要联网下载模型或数据的组件（例如会自动下载 embedding 模型的库）
- 不要过度设计：不引入独立数据库服务、消息队列、多 Agent

## 三、架构：每层"接口 + 一个最小实现"

### 1. 感知层 perception/
职责：把外部输入统一转换成标准对象，**只负责解析，不负责入库**。
- 定义 `PerceivedInput`，输入类型区分：对话文本、待入库文件
- 当前实现**文件输入**：按扩展名分发的解析器注册表，需实现 txt / md / pdf / docx / csv / json；PDF 用文本提取，扫描件 OCR 本次不做（遇到无文本的 PDF 给出明确提示）
- 解析结果为 `ParsedDocument(text, metadata)`，metadata 含文件名、文件哈希、页码或章节标题（能取到的）
- 文件安全：扩展名白名单、大小上限（配置项）、保存文件名做清洗防路径穿越
- 目录结构要便于后续新增输入类型（图片、语音、系统事件），新增时只需加处理器文件并注册

### 2. LLM 层 llm/
- 主用 `ChatOllama`，工厂函数 `build_llm(settings)`；同时提供 `build_embeddings(settings)`（OllamaEmbeddings）
- 配置项：base_url（默认 http://127.0.0.1:11434）、chat 模型名、embedding 模型名、temperature（默认 0.2）、timeout、keep_alive
- **上下文长度 num_ctx 必须作为显式配置项**（默认 8192），因为 Ollama 默认上下文较小，超出会被静默截断，导致工具定义和历史丢失；README 里写明这一点
- 预留"关闭思考模式"的配置项，参数写法以所装 langchain-ollama 版本文档为准
- 预留切换为 ChatOpenAI（对接 OpenAI 兼容服务，如日后改用 vLLM）的开关，但本次不用实现细节
- 启动自检：检查 Ollama 服务可达、所需的 chat 与 embedding 模型已存在；缺失时给出明确的中文提示（含需要在联网机器拉取并拷贝的模型名）

### 3. 规划层 planning/
- ReAct 模式，基于**原生工具调用（tool calling）**，不使用解析 Thought/Action 文本的旧式实现；先确认当前 LangChain 版本推荐的实现（LangGraph 预置 ReAct Agent 或新版 agent 构造函数），选用推荐方式
- 封装 `Planner` 抽象接口 + `ReActPlanner` 实现，对外只暴露 `run(messages, tools) -> AgentResult`，便于将来替换为 plan-and-execute
- 护栏：最大迭代步数（配置项，默认 6）、重复相同工具调用检测、超限时返回友好提示而不是抛异常
- 系统提示词放在独立的 prompts.py，支持注入当前日期；先写占位版本，包含：角色、能力边界（解释/查询/图表）、规则——**解释类问题先调用 search_knowledge，依据检索内容回答并注明来源文件名；检索不到就如实说明，不要编造；只依据工具结果回答**

### 4. 工具层 tools/
目标：后续只需**新增一个文件、写一个函数、加一个装饰器**就能接入新工具。
- `ToolRegistry`：装饰器注册、按名称获取、导出 LangChain 工具列表；启动时自动发现并导入 tools 目录下的模块
- 工具用 pydantic 定义参数（description 写进 Field），采用 LangChain 的 `content_and_artifact` 响应格式：
  - content：给模型看的内容（查询类给简短摘要；检索类给命中的文本片段）
  - artifact：给前端的完整产物（图表配置、表格、大数据），**不进入模型上下文**
- 统一错误处理：参数校验失败或执行异常时返回结构化错误给模型，让它能自行修正，不中断流程
- `DataStore`：存放查询结果并返回 `data_ref`，带过期与数量上限（接口 + 内存版实现）
- `ToolContext`：预留当前用户、数据仓库、知识库、业务接口客户端的位置
- 内置工具（builtin/）：
  - `search_knowledge(query, top_k)`：检索知识库。content 返回命中片段（每段限长，默认 top_k=4）及来源文件名、片段序号；artifact 保存完整片段信息
  - `get_current_time`：用于验证框架
- **不要实现任何雷达业务工具**；README 说明新增工具的步骤

### 5. 记忆层 memory/
当前仅我一人使用，**不需要 sessionId / 多会话**，使用单一全局对话。包含两部分：

**5.1 对话记忆（短期）**
- `BaseMemory` 接口：`load()`、`append(messages)`、`clear()`
- `ShortTermMemory`：内存保存消息列表，**按"轮"裁剪**（保留最近 N 轮，配置项），保证不切断 tool_call 与对应 tool 结果的配对
- 可选持久化到本地 JSON（开关控制，默认关闭）
- 记忆层自行管理消息：Agent 每次调用时由外部传入历史，运行后把新增消息写回；**不要使用 LangGraph 的 checkpointer**（它强制要求 thread_id）

**5.2 知识库（知识记忆）memory/knowledge/**
- `KnowledgeBase` 接口：`ingest(documents) -> IngestReport`、`search(query, top_k) -> list[Chunk]`、`list_sources()`、`delete_source(source_id)`
- 入库流程：`ParsedDocument` → 切块 → embedding（Ollama）→ 写入向量库
- 切块：使用递归字符切分，分隔符适配中文（段落、换行、句号等），chunk 大小与重叠做成配置项（默认约 600 字、重叠约 100 字）；Markdown 优先按标题层级切分，并把标题路径写入 metadata
- 向量库：选一个**本地持久化、无需独立服务**的方案（默认 Chroma 本地目录模式，或同类），封装在接口后面，保证可替换
- 去重：以文件内容哈希为准，同一文件重复上传时替换旧版本而不是重复入库
- 每个片段的 metadata：source_id、文件名、哈希、片段序号、页码或章节标题
- 预留 `Reranker` 接口（本次不实现，默认直通）
- 长期用户记忆（偏好等）只留接口注释，本次不实现

## 四、编排与入口
- `agent/assistant.py`：`RadarAssistant` 串联各层，两条流程：
  - 对话流程：感知层处理输入 → 记忆层加载历史 → 规划层 ReAct 循环 → 写回记忆 → 返回 `AgentResult(text, artifacts, steps)`
  - 入库流程：感知层解析文件 → 知识库 ingest → 返回入库报告（片段数、是否替换旧版本）。**入库是确定性流程，不经过大模型**
- 命令行入口：支持直接对话；`/file 路径` 入库文件；`/kb` 查看已入库文件；`/kb rm 编号` 删除；`/clear` 清空对话记忆；`/exit`
- FastAPI（`app/api.py`），接口使用普通 def（避免阻塞事件循环）：
  - `POST /api/chat`：仅接收文本，返回 text、artifacts、steps
  - `POST /api/knowledge/upload`：文件上传并入库，返回入库报告
  - `GET /api/knowledge/sources`、`DELETE /api/knowledge/sources/{id}`
  - `POST /api/memory/clear`
  - `GET /api/health`：返回 Ollama 与所需模型的检查结果
- 日志：logging 结构化输出，每一步记录工具名、参数、耗时、结果摘要；入库与检索也要记录

## 五、目标目录结构
radar_agent/
├── app/
│   ├── config.py                 # pydantic-settings，读取 .env / config.yaml
│   ├── main.py                   # CLI 入口
│   ├── api.py                    # FastAPI
│   ├── perception/               # base.py, file_input.py, parsers/
│   ├── llm/                      # factory.py（chat + embeddings + 启动自检）
│   ├── planning/                 # base.py, react_planner.py, prompts.py
│   ├── tools/                    # registry.py, context.py, store.py, builtin/
│   ├── memory/                   # base.py, short_term.py, knowledge/
│   │   └── knowledge/            # base.py, chunking.py, vector_store.py, service.py
│   └── agent/                    # assistant.py, schemas.py
├── data/                         # uploads/, vector_db/, memory.json（加入 .gitignore）
├── tests/
├── .env.example
├── requirements.txt
└── README.md

## 六、验收标准
1. 配置好 Ollama 地址与模型名后，`python -m app.main` 能对话；用 `/file` 入库一个 md 或 pdf 文件后，提问其中的内容，模型会调用 search_knowledge 并在回答中注明来源文件
2. 测试使用**假 LLM 与假 embedding（确定性）**，不依赖真实模型即可通过：工具调用循环、最大步数护栏、重复调用检测、参数错误回传、记忆按轮裁剪、各文件解析器、切块、入库去重与替换、检索、文件安全校验
3. FastAPI 各接口有基本测试（使用 TestClient）
4. README 说明：如何新增工具、如何新增输入类型、如何切换模型、**离线部署清单**（需要在联网机器预先准备的 Python 依赖、Ollama 的 chat 与 embedding 模型）
5. 每层有清晰接口与 docstring，扩展点用 `# EXTEND:` 注释标出

## 七、明确不做（本次范围外）
扫描件 OCR、重排序模型实现、混合检索、多知识库、用户鉴权、多会话与 sessionId、流式输出、多 Agent、真实雷达工具与图表渲染。

## 八、工作方式
先输出目录结构与各层核心接口（类名、方法签名），再生成全部代码。遇到我没说明且会影响设计的点，选最简单的方案，并在最后列出你做的假设。