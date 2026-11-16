# Text-to-SQL Agent · 14 周学习规划

> 制定：2026-11-11 · 节奏：每天 4 小时 · 终点：2027 年春季开学前
> 核心逻辑：**同一个 Text-to-SQL 项目，串起工程化、LangGraph、评估、部署、面试叙事**，不另开新坑。

---

## 0. 终局：三个月后手里有什么

一个仓库：`text2sql-agent`

- FastAPI + LangGraph 的 Text-to-SQL Agent 服务
- 自然语言提问 → Schema 检索 → SQL 生成 → 沙盒执行验证 → 失败自动修正重试（≤3 次）
- 20–30 条人工评估集 + 执行准确率（EX）指标
- Docker Compose 一键启动（app + db + chroma）
- 部署在 Oracle Always Free 或 HF Spaces，链接可点开
- Langfuse 面板可看每次请求的节点链路与 Token 成本（可砍）

面试能讲的三件事：

1. **为什么用 LangGraph 而不是一次 Prompt**：单次生成在 Spider 2.0 上成功率可低到个位数，闭环迭代是刚需。
2. **自修正闭环怎么设计**：校验失败 → 错误信息回填 → 重试 ≤3 次 → 修不好降级返回友好错误。
3. **评估数字**：首轮 EX = X%，重试后 = Y%；哪类问题提升最大、哪类修不了。

---

## 1. 四个阶段

### 阶段一 · 工程化地基（预备 + 第 1–3 周）

目标：FastAPI 从“照教程跑”升级到“自己能设计分层”。先不做 Text-to-SQL。

- 异步：`async def`、`asyncio.gather` 并发、`asyncio.wait_for` 超时
- Pydantic：请求/响应模型、字段校验、`Field(description=...)`
- 分层：`api/routes/` 只做参数校验与调用；`services/` 业务；`repositories/` 数据访问；`Depends` 统一管理 session 与配置
- **不允许**在路由函数里写 SQL 或调 LLM

产出：分层的 CRUD 服务 → 把 Aierokuit 的会话历史模块（`memory.py` 原文层，不含 facts / 摘要）抽成独立 service 重写 → 统一异常 + 结构化日志 + pydantic-settings。

### 阶段二 · LangGraph + 五节点闭环（第 4–8 周）

- 第 4 周：三节点最小图，吃透 State / Reducer / 条件边 / Checkpointer
- 第 5–6 周：①问题改写 ②Schema 检索（Chroma top-k）③SQL 生成 ④沙盒执行验证 + SQL Guard（只允许单条 SELECT）⑤反思修正（错误信息回填，≤3 次）
- 第 7 周：真实业务库 5–10 张表（MySQL/PG），Schema 文档 + 列注释 + 外键关系灌 Chroma
- 第 8 周：Docker Compose（app + db + chroma + healthcheck）

### 阶段三 · 评估与可观测性（第 9–11 周）

- 第 9 周：评估集 20–30 条（简单单表聚合 / 中等 JOIN+GROUP BY+时间 / 困难窗口函数+CTE+多步），每条配标准 SQL
- 指标三个：**VSR**（有效 SQL 率）、**EX**（执行准确率，主指标）、**重试后准确率**
- 第 10 周：消融——有/无 Schema 检索、有/无重试；few-shot 单独一组
- 第 11 周：Langfuse self-hosted（开源、MIT、框架无关，Docker Compose 起来）

### 阶段四 · 部署 + 面试收口（第 12–14 周）

- 第 12 周：Oracle Cloud Always Free（ARM）或 HF Spaces（Docker 模式）；README 写架构图、启动方式、评估数字、已知局限
- 第 13–14 周：五个问题的 1–2 分钟答案，反复口述

---

## 2. 日历表（含三处调整）

调整说明：

1. **期末周降级**：1 月第一、二周按国内高校期末季处理，只排可碎片化的轻任务。
2. **春节（2027-02-06，除夕 02-05）**：部署赶在除夕前收口；春节两周只做口述叙事。
3. **加 5 天预备期**：异步 / LangGraph / Chroma 都是新东西，先建仓和补地基，避免第 1 周卡死。

| 周 | 日期 | 内容 | 硬产出 | 备注 |
| --- | --- | --- | --- | --- |
| 预备 | 11-11 ~ 11-15 | 建仓、分层目录、路由表；异步/Pydantic 预习 | 骨架能起、`/health` 200 | 今天开始 |
| 1 | 11-16 ~ 11-22 | 异步 + Pydantic + 分层 CRUD | CRUD 跑通，路由零 SQL | |
| 2 | 11-23 ~ 11-29 | 会话历史 service 重写（原 `memory.py` 原文层，不含 facts / 摘要） | 接口不变的 service + 回归 | 面试素材① |
| 3 | 11-30 ~ 12-06 | 统一异常 + 结构化日志 + pydantic-settings | 统一错误结构、request_id | |
| 4 | 12-07 ~ 12-13 | LangGraph 三节点图 | 能跑的图 + reducer 笔记 | **最易卡** |
| 5 | 12-14 ~ 12-20 | 五节点①：改写 / 检索 / 生成 | 端到端出 SQL | |
| 6 | 12-21 ~ 12-27 | 五节点②：沙盒 / Guard / 反思重试 | 闭环转起来 | **红线 1**；余量接多轮追问 |
| 7 | 12-28 ~ 01-03 | 真实业务库 + Schema 灌库 | 真库可用 | 元旦轻 |
| 8 ⚠️ | 01-04 ~ 01-10 | 期末周：只搭 compose 骨架 | `compose up` 能起 | 降级 |
| 9 ⚠️ | 01-11 ~ 01-17 | 期末周：评估集题目 + 标准 SQL | 评估集 v1 | 降级 |
| 10 | 01-18 ~ 01-24 | 评估跑通 + 三指标 | **首版数字** | **红线 2** |
| 11 | 01-25 ~ 01-31 | 消融实验 | 对照表 | |
| 12 | 02-01 ~ 02-04 | 部署 + README | 可点开的 demo | **红线 3**（除夕前） |
| 春 | 02-05 ~ 02-14 | 春节：只口述叙事 | 5 个问题的 1 分钟版 | 家庭时间 |
| 13 | 02-15 ~ 02-21 | 叙事定稿 + Langfuse（可选） | 答案卡 | 可砍 |
| 14 | 02-22 ~ 02-28 | 缓冲：修 demo / README / 模拟面试 | 简历条目 + 链接 | 开学前 |

**红线（能保就保）**：第 6 周闭环、第 10 周数字、第 12 周 demo 可访问。
**延期砍单顺序**：Langfuse → 消融第三组 → README 美化 → 叙事周压缩。**评估数字与部署永不砍。**

---

## 3. 每日与每周节奏

每天 4 小时：

| 时段 | 时长 | 做什么 |
| --- | --- | --- |
| 开场 | 20 min | 回看昨天笔记，写下今天只做的一件事 |
| 主战 | 2 h | 写代码，只碰一个模块 |
| 修复 | 1 h | 跑测试、调 bug、补边界 |
| 收尾 | 40 min | 记三行：做了什么 / 卡在哪 / 明天第一步 |

每周日 30 分钟复盘：本周产出对不对得起 28 小时；下周任务按实际进度重排。

---

## 4. 明确不做

- 多 Agent 协作
- 前端页面（Swagger 就是前端）
- 微调 / LoRA
- 刷 Spider / BIRD SOTA
- K8s

---

## 5. 复用清单

| 已有资产 | 用在哪 |
| --- | --- |
| Aierokuit 会话历史模块（`runtime/memory/memory.py`） | 第 2 周抽成独立 service；多轮追问在第 6 周闭环后用 LangGraph checkpointer 接，赶不及顺延到第 9 周降级周 |
| RAG 经验（清洗 / Rerank / RRF） | Schema 检索；效果不够时加“向量 + 表名关键词”混合召回 |
| 30s 超时 + 异常处理 | LangGraph 节点级超时（`asyncio.wait_for`） |
| Docker（11-11 已实操） | 第 8 周 compose、第 12 周部署 |

---

## 6. 进度记录（每周更新一行）

| 周 | 计划产出 | 实际产出 | 数字 / 卡点 |
| --- | --- | --- | --- |
| 预备 | 骨架 + 路由表 | 骨架 + 路由表 + schemas + services 桩 + 两个路由 + main，全部经真 HTTP 验过（提交 `21213cd`，14 文件 806 行）；四表种子数据 customers/products/orders/order_items（提交 `9ee4f19`） | 20/30/200/401 行，7 项完整性检查全过；200 张订单全覆盖、0 孤儿行、0 单价错配；卡点=PowerShell 的 `curl` 别名吞参数、PyCharm 自动暂存导致索引存旧版、Swagger `/docs` 白屏是 CDN 被墙不是服务坏、日期分开抽年月日造出 `2-30` 这类非法日期（改用 `date + timedelta`）、`.gitignore` 无末换行导致追加粘连 |
| 1 | CRUD 跑通 | （11-14 提前开工）异步三组对照；`app/db.py` 路径集中；`repositories/customers.py` 首条真查询（limit 参数 + dict 返回，`975bf8e`）；11-15 补齐 CRUD 四条路由，全部 route→service→repository 三层：GET（`6bacfce`）、POST 201 + 回查（`c6c411d`）、DELETE/PUT 用 rowcount 判 404（`d2e3221`） | 顺序 3.03 / gather 1.01 / 超时 0.50；改 `time.sleep` 后 3.00 / 3.00 / 1.00 且超时不再抛错；curl 实测 GET 200（limit=3 回 3 条、limit=50 截到 20、limit=0 返 422）、POST 201 带新 id、DELETE 204→404、PUT 204→404；分层自检双向过：SQL/connect 只在 `repositories/`（services 唯一命中是 text2sql 桩返回的字符串）、`HTTPException` 只在 `routes/`、repositories 无业务判断；表回到 20 行基线。卡点=`with sqlite3.connect` 不关连接（改 `closing`）、`Row` 不能被 Pydantic/json 序列化、`closing` 不 commit（写操作要显式提交）、`Depends()` 漏写时 BaseModel 参数变请求体（GET 报 422 `loc:['body']`）、`response_model` 单对象配列表=500、service 同名 import 再 def=递归、新连接 `lastrowid` 为 `None` 不能当 max id、PyCharm 自动暂存造成 AM 态、`python tools/seed_db.py` 报 ModuleNotFoundError（要用 `python -m tools.seed_db`） |
| 2 | service 重写 | | |
| 3 | 异常 + 日志 | | |
| 4 | 最小图 | | |
| 5 | 端到端出 SQL | | |
| 6 | 闭环 | | |
| 7 | 真库 | | |
| 8 | compose | | |
| 9 | 评估集 | | |
| 10 | 首版数字 | | |
| 11 | 消融 | | |
| 12 | 部署 | | |
| 13–14 | 叙事 | | |

---

## 7. 第 0 周任务清单

- [x] 建独立仓库 `text2sql-agent`（不塞进 Aierokuit），`git init`
- [x] 画路由表：资源 × 方法 × 路径
- [x] 建分层目录：`api/ services/ repositories/ schemas/ core/`，只让 `/health` 跑起来
- [x] 异步小练习：顺序 vs `gather` 的耗时对比 + `wait_for` 超时（11-14 完成）
- [x] Pydantic 小练习：一个请求模型 + 一个响应模型，看 422 报文
