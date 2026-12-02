# Text-to-SQL Agent

一个面向工程实践与 Agent 评测的可审计 **Text-to-SQL 数据分析 Agent**（FastAPI + SQLite + `sqlglot` AST SQL Guard + 手写 Agent Loop + LangGraph）。

## 当前技术栈与架构

- **Web 与配置**：FastAPI 三层架构（`routes -> services -> repositories`）、Pydantic v2、统一异常处理外壳、`ContextVar` + `request_id` JSON 结构化日志、`pydantic-settings`
- **安全沙盒（SQL Guard）**：`sqlglot` AST 单语句与只读校验、表名白名单、SQLite `mode=ro` + `PRAGMA query_only = ON`、`fetchmany(max_rows)` 行数上限
- **Agent 核心**：
  - `app/agent/loop.py`：手写 Agent Harness Loop（结构化 `ToolError` 与策略表、多 `tool_calls` 成对回填、重复失败去重、Token 预算熔断）
  - `app/agent/graph.py`：LangGraph 三节点图（`planner -> tools -> finalize` + `MemorySaver` 多轮存档）
- **测试**：`uv run pytest -q`（当前 **30 passed**）

```text
app/
├── main.py              # FastAPI 装配、中间件、统一异常处理器
├── api/routes/          # 路由层（health / customers / memory / query）
├── schemas/             # Pydantic 请求/响应模型
├── services/            # 业务规则与编排（memory / text2sql）
├── repositories/        # SQLite 数据访问与只读沙盒执行
├── tools/               # get_schema / execute_readonly_sql / ToolError / policy
└── agent/               # 手写 Loop（loop.py）+ LangGraph（graph.py）
```

---

## 14 周开发与学习计划表

> 详细说明与交接文档见 [docs/text2sql-learning-plan-2026-11-11.md](docs/text2sql-learning-plan-2026-11-11.md) 与 [docs/HANDOFF.md](docs/HANDOFF.md)。

| 周 | 日期 | 内容 | 硬产出 | 状态 |
| --- | --- | --- | --- | --- |
| 1 | 11-16 ~ 11-22 | 异步 + Pydantic + 分层 CRUD | CRUD 跑通，路由零 SQL | ✅ 已完成 |
| 2 | 11-23 ~ 11-29 | 会话历史 service 重写 | 三层架构 + 5 条单测 | ✅ 已完成 |
| 3 | 11-18 ~ 11-24 | 统一异常 + 结构化日志 + `pydantic-settings` | 统一错误外壳、`request_id`、`.env` 配置 | ✅ 已完成 |
| 3.5a | 11-24 | 两个 Tool（`get_schema` / `execute_readonly_sql`）+ 手写 Agent Loop 主体 | `ToolError` + 策略表 + 18 条单测 | ✅ 已完成 |
| 3.5b | 11-27 ~ 12-06 | **Loop 健壮性 + SQL Guard 闭环 + API 接入**：参数容错、多 `tool_calls`、去重、Token 预算；SQLite 只读连接 + 单语句 + LIMIT；接入 `POST /queries` | 手写 Agent 端到端可用 + Guard/Loop 单测 | ✅ 已完成 |
| 4 | 12-07 ~ 12-13 | LangGraph 三节点最小图（State / Reducer / 条件边 / `MemorySaver` Checkpointer） | 能跑的三节点图 + 状态流转笔记 | ✅ 已完成 |
| 5 | 12-14 ~ 12-20 | **五节点核心流水线**：问题改写 + Schema 检索（解决多表扩展）+ SQL 生成 + 沙盒执行 + 反思修正 | 端到端出 SQL 与结果 | 🚧 **当前阶段** |
| 6 | 12-21 ~ 12-27 | 真实多表库（5–10 表）+ 多轮追问（Checkpointer + 上下文裁剪）+ Guard 全量回归 | 多轮闭环转起来，Guard 测试全过 | ⏳ 待开始（红线 1） |
| 7 | 12-28 ~ 01-03 | Docker Compose（app + db + healthcheck）+ Streamlit 简易问答页雏形 | `compose up` 能起、页面可点开 | ⏳ 待开始 |
| 8 ⚠️ | 01-04 ~ 01-10 | 期末周：编写 30 条 / 7 类评测集 + 标准 SQL（v1） | 评估集 v1 | ⏳ 降级轻任务 |
| 9 ⚠️ | 01-11 ~ 01-17 | 期末周：编写自动化评测脚本骨架（EX、延迟、Token 统计） | 一键跑评测脚本 | ⏳ 降级轻任务 |
| 10 | 01-18 ~ 01-24 | 评估跑通 + 指标矩阵（首轮 EX / 重试后 EX / 拦截率 / p50、p95 / 成本） | **首版数字** | ⏳ 待开始（红线 2） |
| 11 | 01-25 ~ 01-31 | 读 Trace 定位 Badcase 归因 + 消融实验（有/无检索、有/无重试） | 对照表 + Badcase 占比 | ⏳ 待开始 |
| 12 | 02-01 ~ 02-04 | 部署（Oracle / HF 二选一）+ Streamlit 联调 + README 四件套 | 可访问的线上 Demo | ⏳ 待开始（红线 3） |
| 春 | 02-05 ~ 02-14 | 春节：只口述叙事 | 5 个核心问题的 1 分钟版 | ⏳ 家庭时间 |
| 13 | 02-15 ~ 02-21 | MCP / Skills 小实验（把 `get_schema` 暴露为 MCP Tool）+ 叙事定稿 | 一个 MCP Tool + 简历条目 | ⏳ 待开始 |
| 14 | 02-22 ~ 02-28 | 缓冲：修 Demo / README / 模拟面试 | 投递就绪 | ⏳ 待开始 |

---

## 本地运行与测试

```powershell
# 1. 安装依赖
uv sync

# 2. 运行全量测试
uv run pytest -q

# 3. 启动 API 服务
uv run uvicorn app.main:app --reload
```
