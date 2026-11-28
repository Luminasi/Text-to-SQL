# Text-to-SQL Agent · 14 周学习规划

> 制定：2026-11-11 · 修订：2026-11-17（按北京 AI Agent 岗位要求重排：工具调用 / Agent Loop / 评测归因 / 可靠性加权）
> 节奏：每天 4 小时 · 终点：2027 年春季开学前
> 核心逻辑：**同一个项目，把它做成“可审计的数据分析 Agent”，而不是“一个 SQL 生成器”**。

---

## 0. 终局：三个月后手里有什么

一个仓库：`text2sql-agent`

- FastAPI + LangGraph 的 Text-to-SQL Agent 服务
- **两个标准 Tool**：`get_schema` / `execute_readonly_sql`，带名称与描述、参数 Schema、参数校验、权限边界、超时、重试、错误返回、调用日志
- **Agent Loop**：最多 8 步、Token 预算、工具失败重试、何时重规划、何时终止、防死循环
- **多轮追问**：短期历史 + 会话摘要 + 上下文裁剪 + 用户纠正（checkpointer 接）
- **评测集 30 条、分 7 类**，指标矩阵：首轮 EX、重试后 EX、任务完成率、工具调用成功率、p50/p95 延迟、Token 成本、SQL 拦截率、badcase 占比
- **SQL Guard**：AST 解析 + 只读账号 + 单语句 + 查询超时 + 行数上限 + 禁危险函数 + 独立测试库
- 统一错误结构 + `request_id` + JSON 日志（第 3 周落地）
- Docker Compose 一键启动；部署 Oracle 或 HF **二选一**；Streamlit 简易界面
- README 只保留四件：架构图、启动方式、指标、已知局限

面试能讲的三件事：

1. **为什么是 Agent 而不是一次 Prompt**：工具调用 + 错误恢复闭环；单次生成为什么不够。
2. **工具契约与安全边界**：参数校验、只读账号、AST 拦截、超时与行数上限各自防什么。
3. **评估数字与归因**：首轮 EX = X%、重试后 = Y%；badcase 里 Prompt / 上下文 / 检索 / 工具实现各占几成。

---

## 1. 四个阶段

### 阶段一 · 工程化地基（预备 + 第 1–3 周，已压缩）

目标：FastAPI 从“照教程跑”升级到“自己能设计分层”。先不做 Text-to-SQL。

- 异步：`async def`、`asyncio.gather`、`asyncio.wait_for` 超时
- Pydantic：请求/响应模型、字段校验、`Field(description=...)`
- 分层：`api/routes/` 只做参数校验与调用；`services/` 业务；`repositories/` 数据访问
- **不允许**在路由函数里写 SQL 或调 LLM

产出（已按新节奏压缩）：
1. 分层 CRUD —— **限 5–7 天，已完成**
2. 会话历史 service（`memory.py` 原文层）—— **限 1–2 天，已完成**
3. 统一异常 + 结构化日志 + pydantic-settings —— 第 3 周

### 阶段二 · 工具工程 + Agent Loop + 五节点（第 4–8 周）

- **先立工具**：`get_schema` / `execute_readonly_sql` 按标准 Tool 规格实现（见 §8.1），再接进图
- 第 4 周：LangGraph 三节点最小图，吃透 State / Reducer / 条件边 / Checkpointer；同时把 Loop 的步数上限与终止条件定下来
- 第 5–6 周：①问题改写 ②Schema 检索（Chroma top-k）③SQL 生成 ④沙盒执行 + SQL Guard（AST / 只读 / 单句 / 超时 / 行限制）⑤反思修正（错误信息回填，≤3 次）
- 第 7 周：真实库 5–10 张表 + 多轮追问（checkpointer）+ 上下文裁剪 / 摘要
- 第 8 周：Docker Compose（app + db + chroma + healthcheck）

### 阶段三 · 评估、Trace 与 badcase 归因（第 9–11 周）

- 第 9 周：评估集 30 条，7 类（见 §8.3），每条配标准 SQL
- 第 10 周：跑通并出**指标矩阵**（不止 EX）：首轮 / 重试后 / 任务完成率 / 工具调用成功率 / p50、p95 / Token 成本 / 拦截率
- 第 11 周：读 Trace 定位 badcase，按 Prompt / 上下文 / 检索 / 工具实现归因；消融（有/无检索、有/无重试、few-shot）
- Langfuse self-hosted 改为**可选**：自己打的 `request_id` + JSON 日志已经能读链路，先学“读 Trace”，不学“部署 Trace”

### 阶段四 · 部署 + MCP 小实验 + 面试收口（第 12–14 周）

- 第 12 周：部署只做 **Oracle 或 HF 二选一**；Streamlit 简易问答页；README 四件套
- 第 13 周：**MCP / Skills 小实验**——把 `get_schema` 暴露成一个 MCP Tool，或写一个 Skill 定义（触发条件、输入输出契约、依赖工具、失败处理）
- 第 13–14 周：五个问题的 1–2 分钟答案 + 模拟面试

---

## 2. 日历表（2026-11-27 修订版）

调整说明：

1. **第 1–3 周及 3.5 周工具+手写 Loop 主体已提前完成**，11-27 ~ 12-06 聚焦“手写 Loop 健壮性 + SQL Guard 闭环 + API 端到端打通”。
2. **期末周降级**：1 月第一、二周（01-04 ~ 01-17）只排可碎片化的轻任务（评测集编写与脚本骨架）。
3. **春节（2027-02-06，除夕 02-05）**：部署赶在除夕前收口；春节期间只做口述叙事。
4. 红线日期不动：第 6 周闭环、第 10 周数字、第 12 周 demo。

| 周 | 日期 | 内容 | 硬产出 | 备注 |
| --- | --- | --- | --- | --- |
| 1 | 11-16 ~ 11-22 | 异步 + Pydantic + 分层 CRUD | ✅ CRUD 跑通，路由零 SQL | 已完成 |
| 2 | 11-23 ~ 11-29 | 会话历史 service 重写 | ✅ 三层 + 5 条单测 | 已完成 |
| 3 | 11-18 ~ 11-24 | 统一异常 + 结构化日志 + pydantic-settings | ✅ 统一错误结构、`request_id`、`.env` 配置 | 已完成 |
| 3.5a | 11-24 | 两个 Tool（`get_schema` / `execute_readonly_sql`）+ 手写 Agent Loop 主体 | ✅ `ToolError` + 策略表 + 18 条单测全绿 | 已完成 |
| 3.5b | 11-27 ~ 12-06 | **Loop 健壮性 + SQL Guard 闭环 + API 接入**：参数容错、多 tool_calls、去重、Token 预算、日志统一；SQLite 只读连接 + 单语句 + LIMIT；接入 `POST /queries` | 手写 Agent 端到端可用 + Guard/Loop 单测 | **当前阶段** |
| 4 | 12-07 ~ 12-13 | LangGraph 三节点最小图（State / Reducer / 条件边 / Checkpointer） | 能跑的图 + 状态流转笔记 | **最易卡** |
| 5 | 12-14 ~ 12-20 | 五节点核心链路：问题改写 + Schema 检索（解决多表扩展）+ SQL 生成 + 反思修正 | 端到端出 SQL 与结果 | |
| 6 | 12-21 ~ 12-27 | 真实多表库（5–10 表）+ 多轮追问（Checkpointer + 上下文裁剪）+ Guard 全量回归 | 多轮闭环转起来，Guard 测试全过 | **红线 1** |
| 7 | 12-28 ~ 01-03 | Docker Compose（app + db + healthcheck）+ Streamlit 简易问答页雏形 | `compose up` 能起、页面可点开 | 趁元旦前搭好 |
| 8 ⚠️ | 01-04 ~ 01-10 | 期末周：编写 30 条 / 7 类评测集 + 标准 SQL（v1） | 评估集 v1 | 降级轻任务 |
| 9 ⚠️ | 01-11 ~ 01-17 | 期末周：编写自动化评测脚本骨架（EX、延迟、Token 统计） | 一键跑评测脚本 | 降级轻任务 |
| 10 | 01-18 ~ 01-24 | 评估跑通 + 指标矩阵（首轮 EX / 重试后 EX / 拦截率 / p50、p95 / 成本） | **首版数字** | **红线 2** |
| 11 | 01-25 ~ 01-31 | 读 Trace 定位 Badcase 归因 + 消融实验（有/无检索、有/无重试） | 对照表 + Badcase 占比 | Langfuse 可选 |
| 12 | 02-01 ~ 02-04 | 部署（Oracle / HF 二选一）+ Streamlit 联调 + README 四件套 | 可访问的线上 Demo | **红线 3**（除夕前） |
| 春 | 02-05 ~ 02-14 | 春节：只口述叙事 | 5 个核心问题的 1 分钟版 | 家庭时间 |
| 13 | 02-15 ~ 02-21 | MCP / Skills 小实验（把 `get_schema` 暴露为 MCP Tool）+ 叙事定稿 | 一个 MCP Tool + 简历条目 | |
| 14 | 02-22 ~ 02-28 | 缓冲：修 Demo / README / 模拟面试 | 投递就绪 | 开学前 |

**红线（能保就保）**：第 6 周闭环、第 10 周数字、第 12 周 demo 可访问。
**延期砍单顺序**：Langfuse → MCP 实验 → 消融第三组 → Streamlit 美化 → 叙事周压缩。**评估数字、部署、SQL Guard 永不砍。**

---

## 3. 每日与每周节奏

每天 4 小时，权重（修订后）：

| 权重 | 内容 |
| --- | --- |
| 35% | Agent Loop、Tool Calling、Memory / 上下文、LangGraph |
| 20% | 评测、Trace、badcase 归因、成本与延迟 |
| 15% | FastAPI、异步、数据库、Docker、安全 |
| 10% | Streamlit 简易 UI、用户反馈、Demo |
| 10% | Python、SQL、Linux、Git、基础算法（碎片时间，不单独开课） |
| 10% | 简历、投递、项目讲解、模拟面试 |

每日执行：

| 时段 | 时长 | 做什么 |
| --- | --- | --- |
| 开场 | 20 min | 回看昨天笔记，写下今天只做的一件事 |
| 主战 | 2 h | 写代码，只碰一个模块 |
| 修复 | 1 h | 跑测试、调 bug、补边界 |
| 收尾 | 40 min | 记三行：做了什么 / 卡在哪 / 明天第一步 |

每周日 30 分钟复盘：本周产出对不对得起 28 小时；下周任务按实际进度重排。

---

## 4. 明确不做

- 多 Agent 协作（单 Agent 的工具调用与错误恢复优先）
- 完整前端（只做 Streamlit / Gradio 简易页，不学组件库和样式）
- 微调 / LoRA
- 刷 Spider / BIRD SOTA（不依赖未经验证的 benchmark 叙事）
- K8s
- Langfuse self-hosted 深度部署（改为读自建 Trace）
- HF 与 Oracle 两套都做（只选一个）

---

## 5. 复用清单

| 已有资产 | 用在哪 |
| --- | --- |
| Aierokuit 会话历史模块（`runtime/memory/memory.py`） | 第 2 周已抽成独立 service（`06d2e76`）；多轮追问第 7 周接 checkpointer |
| RAG 经验（清洗 / Rerank / RRF） | Schema 检索；效果不够时加“向量 + 表名关键词”混合召回 |
| 30s 超时 + 异常处理 | 节点级 `asyncio.wait_for`；第 3 周统一错误结构 |
| Docker（11-11 已实操） | 第 8 周 compose、第 12 周部署 |
| 第 2 周 pytest 实践 | 第 3 周起所有新模块走单测；第 10 周评估脚本同风格 |

---

## 6. 进度记录（每周更新一行）

| 周 | 计划产出 | 实际产出 | 数字 / 卡点 |
| --- | --- | --- | --- |
| 预备 | 骨架 + 路由表 | 骨架 + 路由表 + schemas + services 桩 + 两个路由 + main，全部经真 HTTP 验过（提交 `21213cd`，14 文件 806 行）；四表种子数据 customers/products/orders/order_items（提交 `9ee4f19`） | 20/30/200/401 行，7 项完整性检查全过；200 张订单全覆盖、0 孤儿行、0 单价错配；卡点=PowerShell 的 `curl` 别名吞参数、PyCharm 自动暂存导致索引存旧版、Swagger `/docs` 白屏是 CDN 被墙不是服务坏、日期分开抽年月日造出 `2-30` 这类非法日期（改用 `date + timedelta`）、`.gitignore` 无末换行导致追加粘连 |
| 1 | CRUD 跑通 | （11-14 提前开工）异步三组对照；`app/db.py` 路径集中；`repositories/customers.py` 首条真查询（limit 参数 + dict 返回，`975bf8e`）；11-15 补齐 CRUD 四条路由，全部 route→service→repository 三层：GET（`6bacfce`）、POST 201 + 回查（`c6c411d`）、DELETE/PUT 用 rowcount 判 404（`d2e3221`） | 顺序 3.03 / gather 1.01 / 超时 0.50；改 `time.sleep` 后 3.00 / 3.00 / 1.00 且超时不再抛错；curl 实测 GET 200（limit=3 回 3 条、limit=50 截到 20、limit=0 返 422）、POST 201 带新 id、DELETE 204→404、PUT 204→404；分层自检双向过：SQL/connect 只在 `repositories/`（services 唯一命中是 text2sql 桩返回的字符串）、`HTTPException` 只在 `routes/`、repositories 无业务判断；表回到 20 行基线。卡点=`with sqlite3.connect` 不关连接（改 `closing`）、`Row` 不能被 Pydantic/json 序列化、`closing` 不 commit（写操作要显式提交）、`Depends()` 漏写时 BaseModel 参数变请求体（GET 报 422 `loc:['body']`）、`response_model` 单对象配列表=500、service 同名 import 再 def=递归、新连接 `lastrowid` 为 `None` 不能当 max id、PyCharm 自动暂存造成 AM 态、`python tools/seed_db.py` 报 ModuleNotFoundError（要用 `python -m tools.seed_db`） |
| 2 | service 重写 | 会话历史三层 + `/memory` 三接口（`06d2e76`）；计划改名（`bcfd5c7`）；手写 5 条单测（`333a817`） | 5 条全绿；变异验证：去掉去重 / 空值守卫各被 1 条测试抓住；`keep` 公式改错一开始漏网（`max=2` 时 keep==max），改 `max=6` 后能抓住；真实 `data/memory.json` 全程未被测试写入。卡点=模块常量不在 `self` 查找链、`self.MAX_RECORDS` 大小写、pytest 顶层代码导致采集失败、隔离要同时换 `DATA_DIR` 与 `MEMORY_FILE` |
| 3 | 异常 + 日志 + settings | `request_id` 中间件 + 四个全局异常处理器（`fc72ff5`）；JSON 结构化日志（`app/core/logging.py` + 中间件 `_log_request`）；pydantic-settings（`app/core/config.py` / `.env.example`） | 11 条测试全绿；404 / 422 / 500 三类响应外壳统一，body 的 `request_id` 与 `X-Request-ID` 一致；`APP_MAX_RECORDS=7` 流到业务常量、`=abc` 启动即 ValidationError；`APP_LOG_LEVEL=WARNING` 后 INFO 日志消失、只剩 JSON 行。卡点=中间件是包裹不是并行、未捕获异常走 FastAPI 外层 ServerErrorMiddleware 不带 id（要靠四个 handler 兜）、`uvicorn.error` 冒泡导致每行日志打两遍（`propagate=False` 修）、`basicConfig` 不加 `force=True` 会被 uvicorn 配置覆盖 |
| 4 | 最小图 | | |
| 5 | 端到端出 SQL | | |
| 6 | 闭环 | | |
| 7 | 真库 + 多轮 | | |
| 8 | compose | | |
| 9 | 评估集 | | |
| 10 | 首版数字 | | |
| 11 | 消融 + 归因 | | |
| 12 | 部署 | | |
| 13 | MCP 实验 + 叙事 | | |
| 14 | 缓冲 | | |

---

## 7. 第 0 周任务清单

- [x] 建独立仓库 `text2sql-agent`（不塞进 Aierokuit），`git init`
- [x] 画路由表：资源 × 方法 × 路径
- [x] 建分层目录：`api/ services/ repositories/ schemas/ core/`，只让 `/health` 跑起来
- [x] 异步小练习：顺序 vs `gather` 的耗时对比 + `wait_for` 超时（11-14 完成）
- [x] Pydantic 小练习：一个请求模型 + 一个响应模型，看 422 报文

---

## 8. 强化清单（2026-11-17 修订新增）

### 8.1 两个工具的规格

| 字段 | `get_schema` | `execute_readonly_sql` |
| --- | --- | --- |
| 名称 / 描述 | “取指定表的列名、类型、注释、外键” | “执行单条只读 SELECT，返回行数据” |
| 参数 Schema | `{table?: string, keyword?: string}` | `{sql: string}` |
| 参数校验 | 表名走白名单 | 非空、长度上限 |
| 权限 | 只读 | 只读账号连接、独立测试库 |
| 超时 | 3 s | 5 s（`asyncio.wait_for`） |
| 重试 | 不重试 | 仅连接类错误重试 1 次 |
| 幂等 | 天然幂等 | 只读天然幂等 |
| Schema 时效 | 每次实时读 `information_schema`，附 DDL 版本指纹；不缓存旧快照 | 执行前按当前 Schema 校验列名，指纹变了就丢弃旧结果与旧缓存 |
| 错误返回 | 统一错误结构 | 语法错误 / 拦截原因 / 超时，各带 code |
| 日志 | 调用耗时、表名 | 调用耗时、是否被拦截、行数 |

### 8.2 Agent Loop 必须能讲清

- 模型如何决定调用哪个工具（工具描述 + Schema 怎么影响选择）
- 工具失败后：直接重试 / 改参数重试 / 重新规划 / 放弃，各在什么条件下发生
- 终止条件：拿到可执行结果、达到最大步数、Token 预算耗尽、连续失败
- 防死循环：步数上限 ≤8、相同失败不重复重试、每轮必须产生新信息
- 最大步数与 Token 预算的关系：预算先于步数耗尽怎么办

### 8.3 评估集（30 条，7 类）

| 类别 | 条数参考 | 考什么 |
| --- | --- | --- |
| 简单单表查询 | 6 | 基础生成 |
| JOIN + 聚合 | 6 | 多表关系 |
| 时间与筛选 | 5 | 日期边界（不拆年月日） |
| 多轮追问 | 5 | 上下文继承与纠正 |
| 模糊问题 | 4 | 改写与澄清 |
| 错误 Schema | 2 | 不存在的表/列如何处理 |
| 危险请求 | 2 | 拦截率（DELETE / 多语句 / 危险函数） |

指标：首轮 EX、重试后 EX、任务完成率、工具调用成功率、p50/p95、Token 成本、SQL 拦截率、badcase 分类占比。

**Schema 漂移（横切场景）**：企业库会改表。每次 DDL 后全量重跑评估，单独记“改表前 / 改表后”的 EX 差；`错误 Schema` 一类至少 1 条写成“列被改名后旧 SQL 失效”。

### 8.4 可靠性清单（第 6 周验收）

- [ ] AST 解析（`sqlglot` 或 `sqlparse`），不是字符串判断
- [ ] 只读数据库账号
- [ ] 禁止多语句
- [ ] 禁止文件读写与危险函数
- [ ] 查询超时 + 返回行数上限
- [ ] 独立测试数据库（不与演示库混用）
- [ ] 统一错误结构（`code` / `message` / `request_id`）
- [ ] Schema 变更：DDL 指纹 + 检索索引重建 + 执行报错回填重试
