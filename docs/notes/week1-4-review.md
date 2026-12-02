# Text-to-SQL Agent · 第 1–4 周全盘复习指南

> 适用阶段：完成第 1 周（工程地基）至第 4 周（LangGraph 三节点最小图 + Checkpointer）  
> 目标：把写过的代码串成完整技术体系，直接对齐 **AI Agent 开发实习面试** 的高频提问。

---

## 一、项目全局架构总览

本项目定位不是“调接口生成 SQL 的脚本”，而是一个**可审计、带安全护栏与可控重试预算的数据分析 Agent 服务**。

```mermaid
flowchart TD
    Client["HTTP 客户端 (POST /queries)"] --> MW["request_id 中间件 (app/core/middleware.py)"]
    MW --> Route["路由层 (app/api/routes/query.py)\nPydantic 校验 + 计时"]
    Route --> Service["服务层 (app/services/text2sql.py)\n业务胶水"]
    Service --> Agent["Agent 编排层\nloop.py (手写 Harness) / graph.py (LangGraph)"]
    Agent -->|决策| LLM["OpenAI 兼容接口 (planner)"]
    Agent -->|受控调度| Tools["工具层 (app/tools/)\nschema.py / readonly_sql.py"]
    Tools -->|AST + 白名单 + 超时| Repo["仓库层 (app/repositories/)\n唯一的 SQL 执行层"]
    Repo -->|mode=ro + query_only + fetchmany| DB[("SQLite sales.db")]
```

### 四条工程硬边界（面试常考“代码怎么分层”）
1. **路由层（`app/api/routes/`）**：只负责接请求、靠 Pydantic 校验入参、调 `services/`、抛 `AppError`；**绝不直接写 SQL 或调 LLM**。
2. **服务层（`app/services/`）**：负责业务规则（如记忆去重、截断、空值校验）与流程编排（衔接路由与 Agent）。
3. **工具层（`app/tools/`）**：负责参数契约校验、白名单、AST 安全拦截、超时保护（`asyncio.wait_for`）、结构化错误（`ToolError`）与调用日志。
4. **仓库层（`app/repositories/`）**：**全项目唯一允许出现 SQL 和 `sqlite3.connect` 的地方**；只返回数据，不做业务判断。

---

## 二、第 1–2 周：Web 后端地基与数据持久化

### 1. FastAPI 请求流转与 Pydantic 契约
* **入参校验**：
  * Body 参数（如 `POST /queries` 的 `QueryRequest`）：FastAPI 自动把 JSON 解析成模型并检查长度/范围（`min_length=3, max_length=200`）；不合法直接拦截并返回 `422`，根本不会进路由函数。
  * Query 参数（如 `GET /customers` 的 `CustomerQuery = Depends()`）：不加 `Depends()` 时，FastAPI 会把 `BaseModel` 当成 Request Body，导致 `GET` 请求报 `422`。
* **出参契约（`response_model`）**：自动校验返回值结构并序列化成 JSON（注意列表接口必须写 `response_model=list[CustomerResponse]`）。

### 2. 异步编程的核心直觉（`async/await`）
* **什么时候 `async` 能提速？**：遇到 **I/O 等待**（如调大模型 API、等网络响应），`asyncio.gather` 可以并发等待，把串行 3 秒压到 1 秒；`asyncio.wait_for(..., timeout=...)` 可以防止某个调用卡死。
* **同步库怎么接进异步服务？**：`sqlite3` 是同步阻塞库，直接放进 `async def` 会卡住整个事件循环。所以在工具层我们用 **`await asyncio.to_thread(read_table_schema, table)`** 把同步查询丢到线程池里跑，再套上 `asyncio.wait_for` 做 3s / 5s 超时熔断。

### 3. 会话历史与原子落盘（`services/memory.py` + `repositories/memory.py`）
* **业务规则收敛在 Service**：
  * 成对写入 `user` + `assistant`；
  * 空白校验抛 `AppError(422)`；
  * 相邻两轮完全重复时跳过写入（去重）；
  * 超过 `max_records` 时裁剪尾部 `keep = keep_records + keep_records % 2`（**保证永远是偶数**，不会把一轮问答从中间截断）。
* **原子写文件（防崩坏）**：`write_messages()` 先写入 `memory.json.tmp`，写完再 `os.replace(TEMP_FILE, MEMORY_FILE)`，防止写到一半断电或崩溃导致原 JSON 文件损坏。
* **测试隔离陷阱**：`MEMORY_FILE` 是在模块 import 时从 `app.db.DATA_DIR` 计算的引用，测试做 `monkeypatch` 时必须同时替换 `app.db.DATA_DIR` 和 `app.repositories.memory.MEMORY_FILE`。

---

## 三、第 3 周：可观测性与统一错误体系

### 1. `request_id` 全链路透传（为什么不用函数传参？）
* `request_id_middleware`（[middleware.py](file:///F:/Text-to-SQL/app/core/middleware.py)）在请求入口生成 12 位 UUID：
  1. 写进 `request.state.request_id`（给异常处理器和响应读取）；
  2. 写进 `ContextVar`（`request_id_var.set(request_id)`）；
  3. 写进响应头 `X-Request-ID`。
* **为什么用 `ContextVar`？**：Service、Agent Loop、Tools 层都拿不到 HTTP `request` 对象，但 `async/await` 会自动延续 `ContextVar`，因此底层每一行 `logger.info` 都能自动带上当前请求的 `request_id`，高并发下日志绝不串线。

### 2. 统一错误外壳与 4 个异常处理器（[errors.py](file:///F:/Text-to-SQL/app/core/errors.py)）
无论发生哪种错误，对外一律返回统一 JSON：`{"error": {"code", "message", "request_id"}}`：
1. `AppError`：主动抛出的业务错误（如 `CUSTOMER_NOT_FOUND` 404、`EMPTY_MESSAGE` 422）。
2. `RequestValidationError`：FastAPI 参数校验失败（统一转成 `VALIDATION_ERROR` 422）。
3. `StarletteHTTPException`：路由层 404 / 405 错误。
4. `Exception`：兜底未知 500 异常，打 `logger.exception` 完整堆栈，**对外隐藏内部细节**。

### 3. JSON 结构化日志与配置外置
* [logging.py](file:///F:/Text-to-SQL/app/core/logging.py) 使用 `JsonFormatter` 输出单行 JSON（含 `ts/level/logger/msg/request_id` 及白名单 `EXTRA_FIELDS`）。
* 接管 `uvicorn` / `uvicorn.error` / `uvicorn.access` 三个 logger，设置 `propagate = False` 防止冒泡打印两遍，并加 `force=True` 防止被 uvicorn 默认配置覆盖。
* [config.py](file:///F:/Text-to-SQL/app/core/config.py) 用 `pydantic-settings` 统一读取 `APP_*` 环境变量，`.env` 不入库，只提交 `.env.example`。

---

## 四、第 3.5 周：Agent Harness、工具契约与 SQL Guard（面试核心）

### 1. 什么是 Agent Harness（决策与执行分离）？
* **核心原则**：**Model-as-Planner, Code-as-Executor**。LLM 是无状态推理引擎，只负责输出 JSON 格式的**调用意图（Intent）**；宿主代码掌控**控制面（Harness）**，模型永远不能自己决定绕过校验去直接连接数据库。
* **为什么必须有 Harness？** 安全边界（防幻觉与注入）、契约自愈（概率输出转确定性参数）、预算与死循环熔断、全链路审计。

### 2. 工具契约与 `ToolError`
* `ToolError`（[error.py](file:///F:/Text-to-SQL/app/tools/error.py)）是**普通 Pydantic 数据模型，不是 Python 异常**。用 `return ToolError(...)` 而不是 `raise`，目的是让错误作为工具结果回填给 LLM 观察并决定下一步。
* 两个标准工具：
  * `get_schema(table)`（[schema.py](file:///F:/Text-to-SQL/app/tools/schema.py)）：白名单 `ALLOWED_TABLES`、3s 超时、读 `PRAGMA table_info`、记录调用耗时。
  * `execute_readonly_sql(ReadOnlySQLRequest)`（[readonly_sql.py](file:///F:/Text-to-SQL/app/tools/readonly_sql.py)）：5s 超时、返回 `QueryResult(columns, rows, row_count)`。

### 3. SQL Guard 纵深防御（四道锁）
1. **单语句解析（防多语句注入）**：用 `[e for e in sqlglot.parse(sql, read="sqlite") if e is not None]`。
   * 过滤 `None` 是为了不误杀合法末尾分号（如 `SELECT * FROM customers;`）；
   * `len(expressions) > 1` 直接拦截返回 `NOT_READONLY`（防 `SELECT ...; DROP TABLE ...;`）。
2. **只读 AST 校验**：检查 `isinstance(expressions[0], exp.Query)`，拦截 `DELETE / UPDATE / INSERT / DROP` 等并返回 `NOT_READONLY`。
3. **表名白名单校验**：提取 `exp.Table`（排除 `CTE` 临时表别名），不在 `ALLOWED_TABLES` 里则返回 `TABLE_NOT_FOUND`。
4. **数据库引擎层双重只读 + 行数上限**（[repositories/readonly_sql.py](file:///F:/Text-to-SQL/app/repositories/readonly_sql.py)）：
   * 文件打开层：`DB_FILE.resolve().as_uri() + "?mode=ro"`（`uri=True`）；
   * 引擎会话层：`PRAGMA query_only = ON;`；
   * 行数上限：`cursor.fetchmany(max_rows)`（默认 100 行），避免在 SQL 字符串末尾强行拼 `LIMIT` 引起语法冲突，同时防止大结果撑爆 LLM 上下文。

### 4. 手写 Agent Loop 的 5 大可靠性防线（[loop.py](file:///F:/Text-to-SQL/app/agent/loop.py) + [policy.py](file:///F:/Text-to-SQL/app/agent/policy.py)）
1. **策略驱动 + Fail-Closed（失败关闭）**：
   * `TERMINATE`（直接终止）：`TABLE_NOT_FOUND`、`UNKNOWN_TOOL`、`NOT_READONLY`、`INTERNAL_ERROR`、以及**未登记错误码**（默认终止）。
   * `RETRY`（可自愈重试）：`TOOL_TIMEOUT`(3)、`INVALID_SQL`(2)、`SQL_EXECUTION_ERROR`(2)、`INVALID_ARGUMENT`(1)。
2. **参数自愈**：`json.loads` 捕获 `JSONDecodeError`、检查 `isinstance(arguments, dict)`、`execute_tool` 校验缺失字段与 `ValidationError`，统一转为 `ToolError(INVALID_ARGUMENT)` 喂回 LLM 自纠，不炸穿主循环。
3. **多 `tool_calls` 协议完整性**：
   * 一轮可并发返回多个 `tool_calls`，必须为**每一个 `tool_call_id`** 都追加一条 `role: "tool"` 消息；
   * 遇到 `TERMINATE` 或超限时**不能在 `for` 循环中途 `return`**，必须先记录 `stop_reason`，等所有工具补齐回复后再在循环外进入 `finalize_after_stop`，否则发给 LLM 收尾时会因缺少 `tool_call_id` 报 400。
4. **防鬼打墙（成功清零 + 相同失败去重）**：
   * 只要工具执行成功，就将 `consecutive_retries`、`last_error_code`、`last_failed_call` 清零，不把之前已恢复的错误算到后面头上；
   * 用 `(tool_name, raw_arguments, error_code)` 追踪确定性错误（`INVALID_SQL` / `SQL_EXECUTION_ERROR` / `INVALID_ARGUMENT`），若模型一字不改重复调用，第 2 次立刻熔断。
5. **双重预算控制**：`MAX_STEPS = 8` 限制推理轮次，`MAX_TOKEN_BUDGET = 12000` 限制 Token 成本；且**先判断 `decision["type"] == "final"` 保住已生成答案，再判断 Token 预算决定是否熔断下一轮**。

---

## 五、第 4 周：LangGraph 状态机与 Checkpointer（[graph.py](file:///F:/Text-to-SQL/app/agent/graph.py)）

### 1. 为什么从手写 Loop 迁到 LangGraph？
手写 `while` 循环跑单轮两步够用，但遇到**多轮断点续传（Checkpointer）、Human-in-the-loop 暂停确认、五节点复杂拓扑（改写->检索->生成->执行->反思）、以及前端节点级流式推送**时，手写 `while` 会迅速退化成难以维护的“面条代码”。

### 2. 三节点最小图的 4 个核心概念
```text
START ──▶ [planner] ──(route_after_planner)──┬── "end" ─────▶ END
              ▲                              ├── "finalize" ─▶ [finalize] ──▶ END
              │                              └── "tools" ────▶ [tools]
              │                                                   │
              └──────(route_after_tools: "planner")───────────────┴──(终止/超步数: "finalize")
```
* **`AgentState`（共用白板）**：`TypedDict(total=False)` 保存 `messages`、`steps`、`total_token`、`consecutive_retries`、`last_error_code`、`last_failed_call`、`stop_reason`、`answer`。
* **`Reducer`（更新规则）**：`messages: Annotated[list[dict], operator.add]` 表示**增量追加**，节点只需 `return {"messages": [新消息]}`，框架自动拼接到旧历史末尾；无 Reducer 的普通字段默认**覆盖写**。
* **`Node`（独立工位）**：`planner_node`、`tools_node`、`finalize_node` 彼此不直接调用，只读 `state` 并向 LangGraph 引擎返回局部更新字典。
* **`Conditional Edge`（条件边）**：`route_after_planner` 和 `route_after_tools` 只读 `state` 返回目标节点名字符串，不修改状态。

### 3. Checkpointer 多轮存档的 3 个必踩坑
Checkpointer（当前用内存版 `MemorySaver`）按 `thread_id` 自动在每个节点后保存整张 `AgentState` 快照，下次同 `thread_id` 进入时会自动读档合并。必须注意：
1. **每轮重置单轮状态**：`run_graph` 入口必须显式传 `steps: 0`、`stop_reason: None`、`answer: None`、`consecutive_retries: 0` 等，否则上一轮残留的 `answer` 会让 `route_after_planner` 直接短路结束。
2. **避免重复插 `system_prompt`**：通过 `await graph.aget_state(config)` 判断 `not snapshot.values`，仅首次对话插入 `system` 消息，后续追问只传 `user` 消息。
3. **与业务 `memory.py` 的分工**：Checkpointer 存的是**图运行现场快照**（含工具中间轨迹，支持暂停恢复）；`memory.py` 面向业务展示、超长历史裁剪与摘要（第 7 周接入）。

---

## 六、面试高频 Q&A 速查（可直接口述）

1. **Q：为什么不用一次 Prompt 直接让 LLM 生成 SQL，而要做成 Agent？**
   > 单次 Prompt 遇到表名字段记错、SQLite 方言写错、或需要分步探查多表关系时只能直接失败。做成 Agent 后，模型可以通过 `get_schema` 动态确认结构，在 `execute_readonly_sql` 报错后依据错误信息自我修正；同时我们用策略表区分了可重试错误（`INVALID_SQL` / `SQL_EXECUTION_ERROR`）和越界终止错误（`TABLE_NOT_FOUND` / `NOT_READONLY`），在可控预算内最大化完成率。

2. **Q：怎么防止大模型把数据库删了或者产生 SQL 注入？**
   > 采用四层纵深防御：工具层用 `sqlglot.parse` 解析 AST，过滤 `None` 后校验单语句且根节点必须是 `exp.Query`；提取 `exp.Table`（排除 CTE）对照表名白名单；仓库层使用 SQLite URI `mode=ro` + `PRAGMA query_only = ON` 双重只读锁；最后用 `cursor.fetchmany(max_rows)` 限制最大返回行数防内存和上下文爆炸。

3. **Q：你们的 Agent Loop 是怎么防止死循环和 Token 失控的？**
   > 三重熔断：第一，总步数上限 `MAX_STEPS = 8` 与总 Token 预算 `MAX_TOKEN_BUDGET = 12000`（先保留 `final` 答案再做预算拦截）；第二，分错误码的重试配额 `MAX_RETRY_STEP`（成功即清零）；第三，对确定性错误记录 `(tool_name, raw_args, error_code)` 指纹，参数一字不改地重复犯错会立刻终止。

4. **Q：为什么有了 `loop.py` 还要迁到 LangGraph？**
   > 手写 Loop 帮我们把 Harness 的底层协议（比如多 `tool_calls` 成对回填 `tool_call_id`、边界容错）彻底吃透；迁到 LangGraph 后，通过 `State` + `Reducer` + `Checkpointer` 天然获得了按 `thread_id` 的多轮状态持久化能力，也为下一周把单环扩展成“改写 -> Schema 检索 -> 生成 -> 执行 -> 反思”五节点图打下清晰拓扑。

5. **Q：为什么异步 FastAPI 接口里调用 `sqlite3` 要套一层 `asyncio.to_thread`？**
   > `sqlite3` 是同步阻塞驱动，如果在 `async def` 路由或工具里直接调用，会卡住整个主事件循环，导致其他并发请求（甚至健康检查）一起卡死。用 `asyncio.to_thread` 把阻塞查询放进线程池，再配合 `asyncio.wait_for` 才能既不阻塞主循环，又实现 3s / 5s 精确超时控制。

---

## 七、第 1–4 周自测 Checklist（复习自检用）

- [ ] 能脱口而出 `route -> service -> tool -> repository` 各自能做什么、绝对不能做什么。
- [ ] 能解释 `ContextVar` 为什么能在不传参的情况下把 `request_id` 带进异步函数和 JSON 日志。
- [ ] 能手画出 `loop.py` 在一轮多 `tool_calls` 出错时，为什么必须等 `for` 循环跑完再 `finalize`。
- [ ] 能说清 `sqlglot.parse` 为什么要过滤 `None`，以及为什么还需要 `mode=ro` + `PRAGMA query_only`。
- [ ] 能不看代码讲出 LangGraph `State`、`operator.add` Reducer、条件边与 `Checkpointer` 重置 `answer` 的原因。
