# HANDOFF · Text-to-SQL Agent 项目交接

> 更新：2026-11-28 · 覆盖范围：第 3.5b 阶段主体已完成（Loop 健壮性 + SQL Guard 闭环 + `POST /queries` 接通，`18 passed`）
> 接手前先读：`docs/text2sql-learning-plan-2026-11-11.md`（14 周计划，含 11-27 修订版日历表）

## 0.1 当前进度覆盖说明

第 3.5b 阶段（11-27 ~ 12-06）已完成 1–5 主体改动：
1. ✅ **Loop 边界容错**：`json.loads` 异常与缺失/非法参数统一转为 `ToolError(INVALID_ARGUMENT)`；
2. ✅ **多 tool_calls 与相同失败去重**（`last_failed_call` 去重 + 成功清零 + `stop_reason` 延迟收尾）；
3. ✅ **Token 预算统计与日志统一**（`MAX_TOKEN_BUDGET = 12000`，`print` 替换为 `logger`）；
4. ✅ **SQL Guard 闭环**：SQLite 双重只读（`mode=ro` + `PRAGMA query_only = ON`）、`sqlglot.parse` 单语句与 `exp.Query` 校验（`NOT_READONLY`）、`fetchmany(max_rows)` 行数上限；
5. ✅ **端到端接入**：`POST /queries`（`schemas/query.py` -> `services/text2sql.py` -> `agent/loop.py`）已接通并通过 `TestClient` 验证。

**下次继续的第一件事**：
- **先逐行讲解本次 `POST /queries` 的 Web 三层串接**（HTTP 请求怎么经过 Pydantic 校验、`async/await`、Service 层和 `run_loop` 流转回来），确保用户完全理解；
- 然后补齐 Loop 与 SQL Guard 单元测试，正式收尾第 3.5b 周并进入第 4 周 LangGraph。

当前教学方式：用户以就业和面试为目标，需要中文、通俗、一步一步讲解；先解释构建思路和职责边界，再让用户自己完成一个小改动，最后检查代码。不要一次性倾倒完整实现，也不要在用户没有要求时擅自大范围重构。不要输出 `.env` 中的 API Key。

---

## 1. 项目定位

- 仓库：`F:\Text-to-SQL`，独立 git，branch `master`，**没有远端**
- 目标：14 周做成“可审计的数据分析 Agent”（FastAPI + LangGraph + 两个标准 Tool + 评测集 + SQL Guard），用于 LLM 应用 / Agent 实习
- 终点 2027-02-28；红线：第 6 周闭环（12-27）、第 10 周首版 EX（01-24）、第 12 周可访问 demo（02-04）
- 技术栈：Python 3.11、uv、FastAPI、Pydantic v2、pydantic-settings、SQLite、pytest

## 2. 常用命令（都在项目根目录执行）

```bash
uv sync                                  # 安装依赖
uv run uvicorn app.main:app --reload     # 起服务，http://127.0.0.1:8000
uv run pytest -q                         # 全量测试（当前 11 passed）
python -m tools.seed_db                  # 重建四表基线 20/30/200/401 行
```

- Swagger `/docs` 在本机常白屏（CDN 被墙），验证接口用 `curl http://127.0.0.1:8000/health`
- Git Bash 下 POST 中文 body 会 400，中文用 `-d @body.json` 走文件

## 3. 架构与分层硬规则

```
app/
├── main.py              装配：路由 + 中间件 + 4 个异常处理器 + setup_logging
├── db.py                路径常量（来自 settings）
├── core/                config.py / logging.py / middleware.py / errors.py / exceptions.py
├── api/routes/          health、customers（GET/POST/DELETE/PUT）、memory（3 接口）、query（桩）
├── schemas/             CustomerQuery / Create / Update / Response
├── services/            customers（透传）、memory（业务规则：去重/裁尾/空值校验）
└── repositories/        唯一的 SQL 层（customers.py、memory.py）
tests/                   11 条，全绿
tools/                   seed_db.py（幂等重建数据库）
```

规则：

1. **SQL 只能出现在 `repositories/`**；`HTTPException`/`AppError` 只在 routes 抛
2. 业务规则（上限、去重、校验）放 services；repo 只返回 `None`/行/rowcount
3. 工具层（3.5 周起）放 `app/tools/`，负责参数校验、白名单、超时、结构化错误、调用日志；SQL 仍下沉到 repositories
4. 配置一律走 `app/core/config.py`（`APP_*` 环境变量），不硬编码路径与阈值

## 4. 三周成果

### 第 1 周 · 工程地基
- 异步对照实测：顺序 3.03s / `gather` 1.01s / `wait_for` 0.50s；前提是 I/O 等待，同步 `sqlite3` 下 `gather` 不变快
- CRUD 四条路由全部打通三层，双向自检过（SQL 只在 repositories、HTTP 错误只在 routes）
- 四表种子数据：customers 20 / products 30 / orders 200 / order_items 401
- 提交：`e15c878`、`975bf8e`、`6bacfce`、`c6c411d`、`d2e3221`、`657fd9a`

### 第 2 周 · 会话历史 service + 测试
- `services/memory.py`：成对写入、完全重复去重、超 `MAX_RECORDS=100` 裁到 `KEEP_RECORDS=20`（保持偶数不断轮）、原子落盘 tmp→replace
- 5 条手写单测；隔离同时换 `db.DATA_DIR` 与 `repo.MEMORY_FILE` 两处名字
- 变异验证：去掉去重/空值守卫各被 1 条测试抓住；`keep` 公式错误在 `max=2` 时漏网，改 `max=6` 才抓到
- 提交：`06d2e76`、`bcfd5c7`、`333a817`

### 第 3 周 · 异常 + 日志 + 配置
- request_id：中间件一次生成，写入 `request.state`（响应侧）、ContextVar（日志侧）、`X-Request-ID` 头（客户端）
- 统一错误外壳：`{"error": {"code", "message", "request_id"}}`；handler 分别覆盖 `AppError` / `RequestValidationError`(422) / `StarletteHTTPException`(404/405) / `Exception`(500，带 traceback)
- JSON 结构化日志：`JsonFormatter` 一行 JSON（ts/level/logger/msg/request_id + method/path/status/duration_ms），接管 `uvicorn` / `uvicorn.error` / `uvicorn.access` 三个 logger
- pydantic-settings：`data_dir / max_records / keep_records / log_level` 外置，`.env` 不入库，只提交 `.env.example`
- 验证：404/422/500 外壳一致且 body id == header id；`APP_MAX_RECORDS=7` 生效、`=abc` 启动即 ValidationError；`APP_LOG_LEVEL=WARNING` 后 INFO 日志消失
- 提交：`fc72ff5`、`17559d0`（`29f4163` 为计划 v2 文档）

## 5. 必须知道的坑

1. 请求顺序：路由匹配 404 → 参数/body 校验 422 → 业务 200/500
2. 未捕获异常绕过中间件后处理，500 的 id 由外层 `Exception` handler 自己补
3. `uvicorn.error` 默认冒泡到 `uvicorn`，两处都挂 handler 会打两遍 → `propagate=False`
4. `logging.basicConfig` 不带 `force=True` 会被 uvicorn 已有配置覆盖
5. request_id 不靠函数传参；service/repo 拿不到 request，日志靠 ContextVar
6. `rowcount` = 本次影响行数；新连接上 `lastrowid` 为 `None`；写操作必须显式 `commit()`
7. 跑 `python -m tools.seed_db` 会把库重置回基线（20 行），手工测试数据全清
8. 测试里 monkeypatch 必须同时改 `app.db.DATA_DIR` 与 `app.repositories.memory.MEMORY_FILE`（后者是 import 时复制的引用）
9. Windows 大小写不敏感：`Errors.py` 与 `errors.py` 本地不报错、Linux/Docker 会炸
10. 文件名误加 `.py` 后缀已发生三次（`memory.json.py`、`.env.py`、`.env.example.py`）

## 6. 测试与工作约定

- 测试由用户**手写**，不接受从其他项目搬运的 AI 测试；可代为修改/运行，但改动要列清单
- 测试要能抓住错误：新加的守卫/约束，用一条违规数据证明它在拦（变异验证）
- 提交信息格式：`feat:` / `docs:` / `app:` / `test:` + 一句指标
- 不提交：`data/`、`.env`、`__pycache__/`、`.idea/`、`.venv/`

## 7. 工作区未提交内容（交接时先处理）

| 项 | 说明 | 建议 |
| --- | --- | --- |
| ` D tools/async_test.py` | 第 1 周异步练习脚本，已删未提交 | 随下个提交一起带上，或单独提交删除 |
| `?? .env.py` | 误带 `.py` 后缀的本地配置 | 删除 |
| `?? .env.example.py` | 误带 `.py` 后缀的模板 | 删除 |
| ` M app/repositories/__init__.py` | IDE 加的空行 | 可忽略或丢弃 |
| ` M tests/test_errors.py` | 用户自己的改动，未提交 | 确认内容后再提交 |

## 8. 原计划：3.5 周工具工程（实际已提前完成主体）

目标：两个不依赖 FastAPI 与 LLM、脚本可直接调用的标准 Tool。按六格渐进，每格可独立运行：

| 格 | 内容 | 验收 |
| --- | --- | --- |
| 1（未开始） | `app/tools/schema.py` 写死版 `get_schema("customers")` | 返回 4 列的固定 dict |
| 2 | 真读 `PRAGMA table_info`（SQL 放 `app/repositories/schema.py`） | 结构与第 1 格一致，数据来自 `sales.db` |
| 3 | 表名白名单 + 结构化错误 `TABLE_NOT_FOUND` | 传不存在的表不抛裸异常 |
| 4 | 3 s 超时 + 调用日志（复用 `app/core/logging.py`） | 日志一行含表名、耗时 |
| 5 | `keyword` 可选参数，模糊匹配多表 | 不传 table 时返回多表结构 |
| 6 | DDL 指纹（schema 版本号） | 返回体带版本，改表后值变化 |

契约（1–6 格不变）：

```python
{"table": "customers",
 "columns": [
   {"name": "customer_id", "type": "INTEGER"},
   {"name": "name", "type": "TEXT"},
   {"name": "city", "type": "TEXT"},
   {"name": "signup_date", "type": "TEXT"},
 ]}
```

第二个工具 `execute_readonly_sql` 规格见计划 §8.1（5 s 超时、只读账号、独立测试库、连接类错误重试 1 次、AST 拦截在第 6 周加）。

## 9. 已拍板 / 待拍板

- 已拍板：评测集推迟到 Agent 落地后再写（原计划第 9 周）
- 已拍板：schema 漂移作为横切场景写入计划 §8（实时读 information_schema + DDL 指纹 + 改表后全量重跑评估）
- 待拍板：结果缓存方案（建议先做精确键缓存，语义缓存留到第 11 周消融）
- 待拍板：竞争力增强两项（一页 ADR + 一条命令跑评估）是否写入计划 §8

## 10. 当前 Agent Loop 代码状态（2026-11-24）

### 10.1 文件职责

- `app/agent/loop.py`
  - `call_llm`：向 OpenAI 兼容接口发送 `messages`、工具定义和 `tool_choice="auto"`。
  - `planner`：分析 `response.choices[0].message`，区分 `tool_call` 和 `final`；解析工具名、JSON 参数和 `tool_call_id`。
  - `execute_tool`：按工具名分发到 `get_schema` / `execute_readonly_sql`；未知工具返回 `ToolError(UNKNOWN_TOOL)`。
  - `finalize_after_stop`：遇到终止错误或最大步骤数时，不再传工具，让 LLM 汇报当前状态。
  - `run_loop`：维护 `system + user -> assistant(tool_calls) -> tool(result)` 消息历史，直到 `final` 或受控停止。
- `app/agent/policy.py`
  - `ToolErrorAction.RETRY / TERMINATE`。
  - `TOOL_ERROR_ACTIONS`：错误码到 Agent 动作的唯一映射。
  - 未登记错误码默认 `TERMINATE`，采用失败关闭策略。
  - `AGENT_SYSTEM_PROMPT`：声明 SQLite、允许访问的四张业务表和只读规则。
- `app/tools/error.py`
  - `ToolError` 是工具层正常返回的 Pydantic 错误对象，不是 FastAPI 的 `AppError` 异常。

### 10.2 当前错误策略

```text
TABLE_NOT_FOUND      -> TERMINATE
UNKNOWN_TOOL         -> TERMINATE
NOT_READONLY         -> TERMINATE
INTERNAL_ERROR       -> TERMINATE
TOOL_TIMEOUT         -> RETRY
INVALID_SQL          -> RETRY
SQL_EXECUTION_ERROR  -> RETRY
INVALID_ARGUMENT     -> RETRY
未知错误码            -> 默认 TERMINATE
```

终止时会把：

```text
错误 code + 错误 message
```

放入 `reason`，交给 `finalize_after_stop` 生成用户可读说明。重试时目前只是让 `while` 进入下一轮，还没有“最多重试一次”或“相同错误不重复”的限制。

### 10.3 已验证结果

- 普通问题：LLM 直接返回 `final`。
- 正常查询：`get_schema -> execute_readonly_sql -> final`。
- 不存在的表：返回 `TABLE_NOT_FOUND` 后直接进入收尾，不再继续探查。
- 未知工具：`execute_tool` 返回 `ToolError(UNKNOWN_TOOL)`。
- 原有测试最近一次为 `11 passed`；新增 `tests/test_agent_policy.py` 后必须重新执行 `uv run pytest -q`，不要直接假设测试数量。
- Windows PowerShell 默认 GBK 可能无法打印日志中的 `↳`；可用 UTF-8 运行，或将日志箭头改成 ASCII `->`。

### 10.4 当前已知问题与下一步

1. **重试预算缺失**：`RETRY` 目前最多可能消耗整个 `MAX_STEPS=10`；需要增加每类错误的重试次数和相同错误去重。
2. **计划要求步数不超过 8**：当前仍为 10，后续要按计划调整，并讨论 Token 预算。
3. **真正的 Python 异常未统一捕获**：LLM 网络失败、`json.loads` 失败、工具参数缺失、Pydantic 校验异常仍可能直接抛出。
4. **多工具调用未处理**：`planner` 目前只取 `message.tool_calls[0]`。
5. **函数命名已改为 `finalize_after_stop`**：如果出现旧名字 `finalize_after_limit`，需要统一替换。
6. **下一阶段再迁移 LangGraph**：先把手写 Loop 的重试、终止和异常边界稳定，再学习 State、Reducer、条件边和 Checkpointer。
7. **Schema 检索 / RAG 尚未开始**：按计划属于后续的 Schema 检索节点，不要现在提前引入复杂向量库。

### 10.5 继续教学时的推荐顺序

```text
错误重试次数
-> 相同失败去重
-> Loop 边界异常处理
-> MAX_STEPS / Token 预算
-> Agent Loop 单元测试
-> LangGraph 三节点最小图
-> 五节点 Text-to-SQL 闭环
```

不要跳过手写 Loop 的可靠性理解，用户明确希望先理解再上 LangGraph。
