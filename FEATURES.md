# 工作台：每个字段是什么（完整版）

插件位置：`~/.workbuddy/plugins/marketplaces/workbench-local/workbench-hud/`
界面由插件 `install.cmd` 注入到客户端原生位置；数据由同一插件的 `main_addon.js` 在主进程读取。

---

## 状态条（输入框上方）

### 第 1 行 · 会话概况

```
deepseek-v4.1-flash │ workbuddy git:(main*) │ 1.24M in · 88k out · 900k cache
```

| 段 | 含义 | 来源 |
|---|---|---|
| `deepseek-v4.1-flash` | 当前模型 | 会话日志 `providerData.model` |
| `workbuddy` | 会话工作目录名 | `sessions.cwd` 的末级目录 |
| `git:(main*)` | 分支；`*` = 有未提交改动 | 主进程在该目录跑 `git rev-parse` + `git status --porcelain` |
| `1.24M in · 88k out · 900k cache` | 本会话 token 累计：输入 / 输出 / 命中缓存 | 日志 `providerData.usage` 的 `inputTokens` / `outputTokens` / `cache_read_input_tokens` |

模型、目录、git 任一项取不到时该段自动隐藏，**不填占位词**。

### 第 2 行 · 上下文与积分

```
Context ████░░░░░░ 46% (459k/1.00M) │ 积分 275.08              ×
```

| 段 | 含义 | 来源 |
|---|---|---|
| `████░░░░░░` | 上下文占用，10 格；≥75% 黄、≥92% 红 | 同下 |
| `46%` | 已用 / 窗口 | `session_usage.used ÷ size` |
| `(459k/1.00M)` | 已用 token / 模型窗口 | 同上，两值都直接读库 |
| `积分 275.08` | **本会话累计积分** | `credit_json` 求和；服务端按请求写入，不是 token×单价 |
| `×` | 隐藏工作台 | 写 localStorage；`Ctrl+Alt+H` 恢复 |

### 第 3 行 · 工具活动（有工具时出现）

```
◐ Bash: python patch.py │ ✓ Read ×12 │ ✓ Grep ×5
```

| 符号 | 含义 |
|---|---|
| `◐` | 该工具有调用正在进行 |
| `✓` | 已完成的调用 |
| `×12` | 本会话累计调用次数 |
| `: 参数摘要` | 文件名 / 搜索词 / 命令前两段 |

来源：日志里 `function_call` 的 `name` 与 `arguments`，用 `callId` 与 `function_call_result` 配对判断"进行中/已完成"。

### 第 4 行 · 子代理（有运行时出现）

```
◐ explore: 查找鉴权代码 (42s)
```

来源：`Agent` 调用的 `description`，括号内是已运行时长。

### 第 5 行 · 待办（任务列表非空时出现）

```
▸ 修复登录问题 (2/5)
```

来源：`TaskCreate` 的 `subject` + `TaskUpdate` 的 `status`。

---

## 侧边栏账本

| 区块 | 内容 | 精确度 |
|---|---|---|
| 本会话 / 今日 / 全部累计 | 积分 | 本会话与累计精确；今日近似 |
| Token · 本会话 | 输入 / 输出 / 命中缓存 / 请求数 | 精确（来自日志） |
| 按模型 | 每个模型的请求次数与 token | 精确 |
| 按会话 · 前 8 | 每个会话的积分 | 精确 |
| 按日 · 近 7 | 每天的积分 | 近似 |

"今日/按日"为什么是近似：`credit_json` 的键是请求 ID，**没有时间戳**，只能按会话的 `updated_at` 归到某一天。这是源数据的限制，不是实现偷懒。

---

## 与原版对照

| claude-hud | 本插件 | 说明 |
|---|---|---|
| 模型 + provider 标签 | ✅ | provider 取自日志，没有就只显示模型名 |
| 项目路径 + git 分支 | ✅ | 含 `*` 脏标记 |
| Context 方块条 + 百分比 | ✅ | 三级配色 |
| 订阅额度 + 重置倒计时 | ➖ | WorkBuddy 无订阅额度概念，该位置用积分 |
| 工具活动行 `✓ Read ×3` | ✅ | 含进行中标记 |
| 子代理行 + 耗时 | ✅ | — |
| 待办行 `(2/5)` | ✅ | — |
| 关闭开关 | ✅ | `×` 按钮 + `Ctrl+Alt+H` |

| ccusage | 本插件 | 说明 |
|---|---|---|
| daily / session | ✅ | 侧边栏"按日""按会话" |
| monthly / weekly | ➖ | 同一份数据按日聚合，换时间窗即可，未做独立视图 |
| blocks（5 小时窗口） | ❌ | 需要逐条请求时间戳，源数据没有 |
| 输入/输出/缓存 token 分列 | ✅ | 侧边栏 Token 区 |
| 按模型拆分 | ✅ | 侧边栏"按模型" |
| 成本（USD） | ➖ | 本机是积分制，不做美元换算 |

---

## 数据来源汇总

| 数据 | 位置 |
|---|---|
| 上下文、积分、会话列表 | `~/.workbuddy/workbuddy.db` → `session_usage` |
| 工作目录 | 同库 → `sessions.cwd` |
| 模型、token、工具、子代理、待办、标题 | `~/.workbuddy/projects/<目录>/<会话ID>.jsonl` |
| git 分支与脏标记 | 在 cwd 执行 `git` |

日志采用**增量读取**：记录已读字节偏移，只解析新增行，不重复扫全文件。

---

## 2026-11-21 改动（复盘后）

| 改动 | 位置 | 原因 |
|---|---|---|
| `total` 改为全表求和 | `tools/query.py` | 原实现 `limit 200` 截断，与本文"全部累计精确"矛盾 |
| 新增 `--session` / `--cwd` | `tools/query.py` | 原实现取"最近更新的会话"当作当前会话，可能报错对象 |
| 输出 `session.percent` | `tools/query.py` | 原来要调用方自己手算百分比，易除零 |
| `git.available` 字段 | `tools/query.py` | 原来 git 不存在时静默留空，无法区分"没有分支"和"没有 git" |
| 数据库缺失/锁定不再抛栈 | `tools/query.py` | 原来会直接抛异常栈，调用方无法优雅处理 |
| 备份带指纹、客户端升级后自动刷新 | `ui/patch.py` | 原来备份永不更新，升级后 install 会把旧版打回去 |
| 安装失败自动还原 | `ui/patch.py` `tools/install.py` | 原来 asar 已改、exe 改失败会留下半状态，客户端起不来 |
| 安装后强制校验 | `ui/patch.py::verify()` + `tools/install.py` | 原来只等窗口出现，不验证补丁是否真的生效 |
| 日志轮转（上限 500 行） | `tools/install.py` | install.log 无限增长 |
| 控制台错误线索 | `ui/inject.js` | 读取失败只在界面显示文字，没有可查的堆栈 |
| 「数据延迟」提示 | `ui/inject.js` | 快照过期时界面仍显示旧数，没有提示 |
| 新增 `tools/selftest.py` | 新文件 | 没有一键判断"能不能用"的入口 |

> **生效方式**：改动写在插件目录，需要重新执行一次安装（`install.cmd` / `tools/install.py`）才会注入到客户端——该操作会重启 WorkBuddy，故不代劳。

| 2026-11-21 13:55 | 积分按请求时间精确归日（credit_json 键内嵌毫秒时间戳） | tools/query.py, ui/main_addon.js | 修复"昨日算进今日" |
| 2026-11-21 13:55 | 会话锚定 + 切换器（标题点击弹列表） | ui/inject.js, ui/main_addon.js | 修复"另一会话抢占显示" |
| 2026-11-21 13:55 | 费用模型并存计价（¥，分时段单价） | 同上 + 设置面板 | bailian 模型按 token 计费，不占积分 |

---

## 2026-11-26 重构：计费单位从「会话级猜测」改为「请求级事实」

### 故障现象

同一会话里在自定义模型（按 token 付费）和平台模型（扣积分）之间切换时：

| 现象 | 实际 |
|---|---|
| 切回平台模型后，账本仍显示「费用 ¥」 | 会话级开关一旦变 true 就不回落 |
| 该轮消息下方显示 `¥0.0000` | 平台轮本来没有 ¥，却按会话单位渲染了 ¥ |
| 侧栏「本会话费用 ¥16.60」但同屏原生显示 ⚡5.54 | 两套单位各算各的，且汇总不区分"当前"与"历史" |

### 根因（三层，都是结构性的）

1. **判定依据错**：用「模型名包含某关键词」判断是否按 token 计费。
   真实依据是 `requestModelId` 的前缀——`custom-local:` = 用户自带密钥。
   模型名会随版本变（`…-1017` → 不带版本号），前缀不会。
   旧规则只是"碰巧命中"，用户换一个自定义模型（如 `custom-local:glm-5.3-flash`）
   就会静默失效，费用变 0 而不是报错。实测全库 29481 条请求只有两种前缀。
2. **粒度错**：单位被当成会话属性（`usesFeeModel` = 本会话出现过任一条费用请求）。
   它是**请求属性**。混合会话把两者压成一个布尔，必然丢信息。
3. **三处重复实现**：`query.py`、`main_addon.js`、`round_meter.js` 各写一份
   patterns 与计价公式。改一处另两处不动，于是 CLI 与界面给出不同答案。

### 改造

| 项 | 变更 |
|---|---|
| 单一真源 | 新增 `tools/billing.json`（数据）+ `ui/billing_core.js`（逻辑）；`tools/sync_billing.py` 把逻辑内联进 `main_addon.js`（asar 里不能 require 外部模块，只能内联） |
| 判定 | 前缀优先（`feePrefixes`），关键词仅作手工兜底（默认留空） |
| 粒度 | `rounds[].unit` 逐轮成立；`session.unit` = **最近一次请求**的单位 |
| 混合会话 | `session.mixed` 为真时，主数字只显示当前单位，另一种单位用暗色小字并列（状态条 / 侧栏 / 抽屉三处都有） |
| 逐轮行 | 按该轮自己的单位渲染；`¥0.0000` 与「平台轮显示 ¥」由此消失 |
| 价格 | 按模型名最长匹配价格表，未配置回落默认价并标 `priced=false`（悬浮卡提示"按默认价估算"） |
| 归集 | `crid → 会话` 映射（来自 JSONL 文件名），会话级费用精确归集，不再按平台记账值比例分摊 |
| 脏数据 | `conversationRequestId` 不全是 ULID（库里有 20 条普通 UUID）。新增范围校验，越界一律视为"无时间"，避免 `fromtimestamp()` 抛错把整个查询打挂 |
| 安装 | 备份丢失时不再拒绝安装：注入是纯插入/追加，`patch.strip_asar()` 按标记反推干净版并重建配套 exe 备份（`tools/repair_backup.py` 可先 dry-run） |
| 自检 | `selftest.py` 增加「计费规则已同步」；备份缺失降级为 WARN 并给修复入口 |

### 验证

```bash
python tools/sync_billing.py          # 同步规则（幂等）
python tools/test_billing.py -v       # 31 项：分类/计价/会话规则/脏数据/三处一致性/真实日志
python tools/selftest.py              # 插件与客户端状态
```

关键回归用例：`custom-local:glm-5.3-flash` 必须判为付费、`glm-5.3-flash` 必须判为积分；
混合会话里切回平台模型后 `session.unit` 必须变回 `credit`。

### 改动文件

`tools/billing.json`、`ui/billing_core.js`、`tools/sync_billing.py`、`tools/test_billing.py`、
`tools/repair_backup.py`（新增）；`ui/main_addon.js`、`ui/round_meter.js`、`tools/query.py`、
`ui/patch.py`、`tools/install.py`、`tools/selftest.py`、`skills/hud/SKILL.md`、
`skills/ledger/SKILL.md`（修改）。

> **生效方式**：执行一次 `install.cmd`（会重启客户端）。安装脚本会先同步计费规则，
> 失败则中止且不改动客户端。

---

## 2026-11-28 修复：子代理（subagents）的 token 与费用被整段漏掉

### 现象

一个"数十 M token"的会话，账本只显示 8M；费用也明显偏低。

### 证据（会话 6403e986）

| 来源 | 文件 | usage 行 | input | output |
|---|---|---|---|---|
| 主线程 | `<会话ID>.jsonl` | 80 | 7,975,354 | 41,342 |
| 子代理 | `<会话ID>/subagents/agent-98dae98f.jsonl` | 172 | 25,062,650 | 463,049 |

- 主文件里 `isSubAgent=true` 的行数 = **0**，子代理请求从不在主文件里；
- 子代理请求在 `credit_json` 里命中 **0** 条（平台不把子代理记进会话积分）；
- 会话费用：修前 ¥0.76（只算主线程），实际 ¥3.53。

### 根因（架构级）

数据模型假设「一个会话 = 一个 .jsonl」，而客户端实际是「一主 + N 个子代理文件」：

| 位置 | 旧行为 | 后果 |
|---|---|---|
| `main_addon.js::fileMap()` | 只读 `<项目>/*.jsonl` 一层 | 子代理文件永远发现不了 |
| `main_addon.js::histOf()` | 单文件游标，会话级结构 | 无法把多文件并进同一会话 |
| `query.py` 的 crid→sid | 用文件 basename | 子代理请求被记成 `agent-x` 假会话：钱进了全局合计，却掉不进任何会话 |
| `query.py` 费用按会话 | 依赖上面的 sid | 会话费用少算，而 `fee_total` 是对的 → 总账 ≠ 各会话之和 |

### 改造

1. `subFiles(sid)` + `scanHistFile(h, sid, file, isSub)`：主文件与子代理文件同属一个会话，
   逐文件维护扫描游标；`h.sub` 单列子代理部分。
2. 截断/重写时**整会话重建**（旧实现只清一个文件，会把其它文件的贡献丢掉）。
3. `.hist.json` 缓存版本 3 → 4：旧缓存数字本就漏了子代理，继续用会"新代码 + 旧错数"。
4. 「当前单位」只跟**主线程**最近一次请求（`h.lastMainModel`）——子代理换了模型不该带偏账本。
5. `query.py::path_sid()` 把子代理请求归到父会话；新增 `session_tokens()`（含 `sub` 明细）。
6. 侧栏 Token 区新增「其中子代理」行，「按会话」悬浮显示每个会话的子代理消耗。
7. 顺带修：主进程读库 `limit 200` → 1000（累计是"对全部会话求和"，200 会静默少算），
   触顶时在账本里明确标注。

### 验证

```
python tools/test_billing.py     → 39 项（新增 subagent_rollup：子代理归父会话/费用/token）
node   scripts/test_hist_scan.js → 8 项（增量不重复、截断重建、sub 单列、主线程模型记录）
真实数据：会话 6403e986 费用 ¥0.7589 → ¥4.0035，token 8.0M → 38.5M（含子代理 25.7M）
```

---

## 2026-11-28 新增：子代理分区（动态/token/费用/时长）+ 状态条缓存命中

### 需求
账本只把子代理并进了总数，看不到"哪个子代理在干活、各自花了多少"。另外缓存命中率只在侧栏，状态条上没有。

### 数据来源（实测会话 6403e986，4 个子代理文件 / 2 类 agent）

| agent | 文件 | input | turns | 工具调用（Top） |
|---|---|---|---|---|
| software-architect | 2 | 106,825,848 | 13 | Bash×221 Read×44 Edit×39 |
| software-engineer | 2 | 76,861,231 | 3 | Bash×153 Edit×68 Read×38 |

### 实现
- `main_addon`：扫描子代理文件时按 `providerData.agent` 分组，累计 token、请求轮次、
  工具调用（`type=function_call` 的 `name`）、每个文件自身的首尾跨度；
  费用按请求归属回填到 agent（`h.subCridAgent`）。
- **时长口径**：`Σ(每个 agent-*.jsonl 自身跨度)`，不是"该 agent 全部请求的首尾差"——
  后者会跨会话中断/隔天继续，实测会报出 918 分钟（15 小时）的假时长。
- 界面：侧栏新增「子代理 · N 个 / 合计 X M / 每个 agent 一行（¥ · 时长）」；
  账本抽屉新增「子代理 · N 个」分区（token · 费用 · 时长，悬浮看工具动态）；
  状态条 Context 之后新增「缓存 83%」。
- CLI：`session.subAgents[]` 与界面同源（name/input/output/turns/files/ms）。
- `.hist.json` 缓存 v4 → v5（分组信息需要重扫才能建立）。

### 验证
```
node scripts/test_hist_scan.js  → 19 项（分组/文件数/工具数/时长=文件跨度之和）
python tools/test_billing.py    → 42 项（含 subAgents 分组）
Chromium 渲染验证 16/16：
  侧栏「子代理 · 2 个 / 合计 184.33M / software-architect ¥12.34 · 1 时 30 分」
  状态条「Context 14% │ 缓存 83% │ 积分 32.26 │ 费用 ¥16.60」
```

---

## 2026-11-28 修正：「压缩次数」在新版客户端恒为 0（检测口径不完整）

### 用户报告
技术设计6 的上下文明显变短过几次，但账本一直显示「压缩 0」。

### 根因（实测）
- 旧版客户端压缩时会写一条 `cmp_` 开头的摘要消息，我们按它计数；
- **新版客户端压缩是静默的**：技术设计6（ae81f8fd）全文 0 条 `cmp_`、0 段摘要文本，
  但 inputTokens 有 3 次下跌：414,874→360,334（-13%）、450,629→307,301（-32%）、346,280→309,106（-11%）；
- 旧会话的 26 次标记全部对应 ≥53% 的下跌，说明"有标记"与"大幅压缩"强相关，
  但**没有标记的下跌同样真实存在**（裁剪旧内容/重建上下文），旧口径完全看不见。

> 我上一轮只验证了"有标记的 6 个会话"就下结论说准确，漏掉了新客户端这个反例，属误判。

### 改造：两个口径分开显示
- `压缩 N`：生成过摘要的压缩次数（`cmp_` 标记，旧版才有）
- `重建 M`：上下文整体变短的次数 —— 下一次请求 inputTokens 比上一次少 ≥10%（前值 ≥20k），
  同一次重建分几步跌（5 分钟内）合并为一次，幅度按整段算；只看主线程，子代理不计
- 悬浮列出近 5 次的时刻与 `from → to（-x%）`
- `.hist.json` v5 → v6（需要重扫才能重建轨迹）

### 验证
```
node scripts/test_hist_scan.js  → 23 项（新增 4 项：聚类/整段幅度/子代理不参与）
python tools/test_billing.py    → 42 项
Chromium 渲染 18/18             → 侧栏「压缩 0 · 重建 2」
真实日志回放（技术设计6）        → 压缩 0 · 重建 3（-13% / -32% / -11%，与用户观察一致）
```

---

## 2026-11-29 新增：账本区分「主代理 / 子代理」token

### 需求
账本只有一个总数 + 一行「其中子代理」，看不出主代理自己花了多少。技术设计6 实测：
主代理 269.9M（32.4%）/ 子代理 564.3M（67.6%），差距巨大但界面只显示合计。

### 根因
`h.sub` 当初只记 `input/output/requests`，没记 `cacheRead/cacheCreate`，
分栏后算不出两边的命中率；也没有任何 `main` 口径。

### 实现
- 主进程：`h.sub` 补 `cacheRead/cacheCreate` 累加；payload 增加 `tokens.main`
  （= 总数 − 子代理，含缓存与请求数）；`.hist.json` v6 → v7（旧缓存缺字段需重扫）
- 界面：Token 区分成「合计 → 主代理 → 子代理」三块，每块都有
  输入（含占比）/ 输出 / 小计 / 缓存命中 / 命中率 / 请求数
- 状态条悬浮、会话 token 总量悬浮、「按会话 · 前 10」都改为主/子分别显示
- CLI：`session_tokens()` 新增 `main` 与各层 `total`

### 验证
```
python tools/test_billing.py   → 42 项（新增：sub 带缓存字段 / main 可算 / main+sub=total）
node scripts/test_hist_scan.js → 23 项
Chromium 渲染 20/20：
  「主代理 · 占输入 16.7% / 输入 1.00M / 缓存命中 900k / 命中率 90.0% / 请求数 2」
  「子代理 · 占输入 83.3% / 输入 5.00M / 缓存命中 4.10M / 命中率 82.0% / 请求数 2」
真实会话：主 269,905,289（32.4%）+ 子 564,267,863（67.6%）= 834,173,152 ✓
```

---

## 2026-11-29 新增：侧栏直接显示「主 / 子」token 数额

### 背景
上一版把主/子分栏放在了账本抽屉里，用户反馈"找不到"。而且抽屉里给的是百分比
（39.7% / 60.3%），看不出谁花了多少绝对值。

### 实现
- 侧栏新增一行标签：`主 231.72M / 子 353.62M`（无子代理时只显示 `主 X`，不出现「子 0」）
- 悬浮提示给明细：各自输入/输出/请求数 + 占比 + 合计
- 新开关 `showMainSubSplit`（默认开），设置面板「主/子 token 分栏」
- 数据源为已有的 `tokens.main` / `tokens.sub`（事件 v7 缓存），无数据结构变更

### 验证
```
Chromium 渲染 → VERIFY PASS 23/23
  侧栏实测文本：「… 缓存命中 83.3% · 主 1.00M / 子 5.00M · 压缩 0 · 重建 2 …」
边界（node 直接跑渲染逻辑）：
  有子代理   → 主 1.00M / 子 5.00M
  子代理为 0 → 主 252.90M        （不出现「子 0」）
  无 sub 字段 → 主 1k
  超大会话   → 主 1002.00M / 子 503.00M
python tools/test_billing.py → 42 项通过
node scripts/test_hist_scan.js → PASS
```

---

## 2026-11-29 新增：侧栏子代理 token 细分到每个 agent

### 背景
一个会话常同时派发多个子代理（技术设计7 实测 3 个，数额 174M/163M/16.5M），
只给「子代理合计」看不出谁最贵。

### 实现
- 侧栏在 `主 X / 子 Y` 之后，按 agent 各占一行：`software-architect 174.03M`
- 超过 4 个只列前 4（`subAgents` 已按 token 降序），其余汇总为「其余 N 个 X」
- 悬浮给每个 agent 的：token、**占子代理总量的比例**、输入/输出、文件数、请求数、时长、费用
- **占比分母是子代理合计，不是会话总输入**：agent 的 token 属于子代理内部，
  除以含主代理的总数会得到「三个 agent 加起来只有 60%」这种看不懂的结果
  （实测技术设计7：正确口径 49.5%+46.4%+4.7%=100.5%；错误口径 29.8%+28.0%+2.8%=60.6%）
- 名字超 18 字符截断加 `…`（侧栏宽 233px）
- 数据侧无改动，复用 `d.subAgents[]`；开关沿用 `showMainSubSplit`

### 验证
```
Chromium 渲染 → VERIFY PASS 25/25
  侧栏标签实测：["缓存命中 83.3%", "主 1.00M / 子 5.00M",
                "software-architect 107.24M", "software-engineer 77.10M", "压缩 0 · 重建 2"]
边界 5/5（node 直跑渲染逻辑）：
  1 个 agent   → 不出「其余」
  5 个 agent   → a1..a4 + 「其余 1 个 100k」
  长名         → software-product-m… 3.00M
  token 为 0   → idle 0（仍显示）
  无子代理     → 只有「主 1.00M」
python tools/test_billing.py → 42 项通过；test_hist_scan → PASS；ruff → All checks passed
```

---

## 2026-11-30 新增：侧栏顶部实时显示「轮次 · 步数」

### 需求
主代理与每个子代理各自「第几轮 / 本轮第几步」需要实时可见，放在侧栏**最上面**
（上下文占用之前），不要放在下面。

### 术语（小白解释）
- **轮次**：你说的每一句话算一轮；模型内部可能连续调很多次工具才答完
- **步数**：这一轮里模型已经调工具的次数（一次模型调用算一步）

### 实现
- 主进程：新增 `liveOf(h)`，输出 `payload.live = {main:{turn,steps,crid,at}, subs:[{name,turn,steps,crid,at}]}`
  - 轮次 = 该侧出现过的 `conversationRequestId` 个数
  - 步数 = 最近一轮内的 usage 行数（与 `reqUsage[crid].steps` 同口径）
  - 子代理按最近活动降序；主代理取最后活跃那一轮
- 界面：`hud-live` 区块插在 `hud-hero` **之前**，三列布局（名称 / 第 N 轮 / X 步）
  - 主代理行加粗；子代理最多 3 行；名字超 14 字符截断
  - 数据超过 3 个 tick 未更新时整块 `.stale` 变淡，不伪装实时
- 开关 `showLiveSteps`（默认开）

### 验证
```
node scripts/test_hist_scan.js → PASS（新增 6 项：main 存在/轮次步数/子代理覆盖/取最近轮/降序）
  切片测试：architect 3 个 crid → 第 3 轮；engineer 1 个 crid → 第 1 轮
渲染边界（node 直跑真实代码段）5/5：
  正常 3 行 / 仅主代理(0 步) / 无数据(空) / 5 个子代理只显示 3 / stale 变淡
真实会话 7ec80506：主代理 第10轮 15步；engineer 第7轮8步 / architect 第15轮12步 / product-manager 第5轮6步
python tools/test_billing.py → 42 项通过；ruff → All checks passed

真浏览器验证（tools/gen_verify_page.py，新增）：
  把真实 inject.js 装进带客户端类名的 DOM 壳（cr-message-list-viewport 等），
  用 __wbHud 桩驱动 boot()，读 #wb-hud-side 真实 DOM
  → VERIFY PASS 8/8
  侧栏文本：主代理 第 12 轮 7 步 / software-archi… 第 2 轮 5 步 / software-engin… 第 1 轮 3 步 / 上下文占用 38%
  位置校验：liveTop=76 < heroTop=171（确实在上下文占用之上），块高 93px
```

---

## 2026-11-30 侧栏重排：token 上顶、上下文占用沉底

### 需求
「上下文显示放最底，子代理/主代理 token 消耗放顶上来」。

### 关键难点
所有行原本共用 `#wb-side-tags` 一个容器（`addSide` 全往里塞），
整体上移会把模型名、缓存命中、压缩次数、启动目录等**杂项一并带上去**。
所以不是"移动某块"，而是必须按语义拆容器。

### 实现
- `addSide(text, tip, box)` 增加第三参，可指定目标容器
- 新增 `<div class="hud-subtokens" id="wb-side-tokens">`，只装主/子 token 与各 agent 明细
- `hud-hero`（上下文占用）整块从 `h5` 开头移到 `hud-tags` 之后
- 新顺序：**实时轮次步数 → 主/子 token → 费用 → 子代理分区 → 杂项 → 上下文占用**
- `.hud-subtokens` 用 flex 布局，`:empty` 时 `display:none` 不占位
- 边界变体由 `WB_VERIFY_NOSUB=1 python tools/gen_verify_page.py` 生成，不改断言代码

### 验证
```
真浏览器 VERIFY PASS 12/12
  侧栏文本：主代理 第 12 轮 7 步 / 主 1.00M / 子 184.33M /
           software-architect 107.24M / 本会话 费用 ¥16.60 / 子代理 · 2 个 /
           缓存命中 311.2% / 上下文占用 38%
  坐标：live=76 < tokens=171 < rows=269 < tags=532 < hero=566
边界（WB_VERIFY_NOSUB=1）：
  文本：主代理 第 3 轮 2 步 / 主 1.00M / 本会话 费用 / 缓存命中 / 上下文占用 38%
  坐标：live=76 < tokens=121 < rows=164 < hero=325
  只显示「主 1.00M」，无「子 0」
python tools/test_billing.py → 42 项通过；test_hist_scan → PASS；ruff → All checks passed
```

---

## 2026-12-03 新增：实时吞吐 tok/s + README/插件说明更新

### 需求
「能否实时计算 tok/s 吞吐速度？另外更新 gh 仓库的 readme 和插件说明，有人点 star 了。」

### 关键发现：不能直接用「输出 ÷ 耗时」
实测 763f286a 会话 897 个样本，按输出大小分桶：

| 输出 tok | 中位耗时 | 直接算出 |
|---|---|---|
| 0–100 | 3.49 s | 27.2 tok/s |
| 100–300 | 3.87 s | 44.7 |
| 300–600 | 4.96 s | 86.0 |
| 600–1200 | 6.55 s | 126.1 |
| 1200+ | 10.85 s | 161.1 |

同一模型差 6 倍 —— 固定开销被摊薄，不是模型变快。
线性拟合：`耗时(s) = 3.751 + 0.00440 × 输出tok` → 固定开销 3.75s、纯生成 227 tok/s。

### 实现
- `speedOf(h, ttftMs)`：`tok/s = Σ输出 ÷ (Σ墙钟 − 请求次数 × 固定开销)`
- **固定开销按「请求次数」扣，不是按轮次**：一轮可能 76 次调用，只扣 1 次会把
  生成时间虚增 281 秒（这是 doubt-driven 复核抓出的真实错误，第一版写错了）
- 严格类型校验：`output` 必须是 number（`Number("300")` 强转曾被污染成 `"900300400"`）
- 样本 < 2 次不出数；分母 ≤ 0 时 tps = null；`ttftMs` 为负/NaN 回退默认
- 子代理独立统计；单次调用平均墙钟 > 90s 的轮次整轮剔除（含长空闲）
- 界面：独立一行 `吞吐 12 样本 218.5 tok/s`，悬浮解释为何要扣开销

### 文档
- README：顶部改为能力清单，新增「为什么不用请求间隔算 tok/s」一节（含分桶实测表）
- README：修正陈旧数字 39 项→42 项、34 项→42 项，补 4 行新功能
- plugin.json：1.1.0 → 1.2.0，description 补新能力，补 homepage/repository

### 验证
```
node scripts/test_hist_scan.js → PASS（33 项，新增 12 项吞吐测试）
  含：按请求次数扣（4 次调用→250 vs 只扣1次的 370）、样本不足不出数、
      负数/字符串/缺时间戳拒绝、ttftMs 负数/NaN 回退、长空闲剔除
真浏览器 VERIFY PASS 15/15
  侧栏实测：主代理 第 12 轮 7 步 / 吞吐 12 样本 218.5 tok/s / 子代理两行
  tooltip 含"已扣掉每次请求约 3.75 秒固定开销"
无速度变体（WB_VERIFY_NOSPEED=1）：不渲染速度行，无 null/NaN 泄漏
真实数据 763f286a：838 次调用、44.9万 tok 输出 → 144 tok/s（表面 71.7）
python tools/test_billing.py → 42 项通过；ruff → All checks passed
```

---

## 2026-12-03 口径修正：吞吐改为「会话全局平均」（对齐 dsh）

### 背景
上一版按「请求次数 × 固定开销」扣减，用户指出：要的是**一个会话的全局平均**，
不是按轮隔断区分。查 dsh 系插件确认了口径。

### 外部依据（已核实原文）
| 项目 | TPS 定义 |
|---|---|
| `@kongjianguan/dsh-tokstat` | 「TPS：输出 Tokens / 解码秒数」 |
| `flyxiu/dsh-simple-tps` | 「按 token 加权，输出总数 ÷ 解码总时长；逐步平均不采用」 |
| `TINGOD2006/dsh-tps` | 「session-wide average since the first token」 |

### 我们的数据约束（实测）
```
日志 type 分布：session-meta / message / file-history-snapshot / reasoning /
               function_call / function_call_result
含 "stream" 或 "dt" 的行数：0
```
→ 拿不到首 token 时刻，无法算精确解码时间，只能用相邻请求间隔近似。

### 三口径实测（会话 763f286a，1029 请求、533,855 输出）
| 口径 | 时长 | 结果 |
|---|---|---|
| 会话首末跨度 | 607,250 秒（跨 7 天） | **0.88 tok/s**（被挂机主导） |
| 剔除 >60s 间隔 | 7,668 秒 | **69.6 tok/s**（采用） |
| 按请求扣 3.75s（上一版） | 603,391 秒 | 0.88 tok/s（同样不可用） |

### 关键实现细节（踩过的坑）
1. **必须用逐次请求时刻**：`reqUsage[crid]` 只存 `first`/`last`（整轮跨度），
   一轮可达 76 步 → 只有 26 个点、`activeSec=0`（实测）。新增 `ru.ts[]` 记录每次调用时刻。
2. 整轮 `output` 按调用次数均分到各 `ts`，避免一轮的输出全记在一个时刻上。
3. `out` 对外取整：均分会带浮点尾数（`457199.0000000009`）。
4. 删除 `TTFT_MS` 常量与扣减逻辑；改为 `IDLE_GAP_MS = 60000`。

### 验证
```
node scripts/test_hist_scan.js → PASS
  含：全局平均 100 tok/s、挂机 1 小时不稀释（200 tok/s）、单条不出数、
      脏数据拒绝、idleGap 非法回退、子代理计入全局、逐次时间优先于 first/last
真浏览器 VERIFY PASS 16/16
  侧栏实测：主代理 第 12 轮 7 步 / 会话平均 839 次调用 72.6 tok/s / 子代理两行
  tooltip：输出 457k tok ÷ 活跃 6299 秒，口径与 dsh 一致，>1 分钟视为挂机
真实数据 763f286a：839 个逐次时间戳、活跃 6299 秒 → 72.6 tok/s
python tools/test_billing.py → 42 项通过；ruff → All checks passed
```

---

## 2026-12-03 修复：吞吐显示 969 tok/s（假数字）

### 现场
装好后侧栏显示：`会话平均 112 次调用 989.0 tok/s`，明显不对。

### 根因（两层，均有证据）
**第一层：缓存旧数据缺 `ts[]`**
```
.hist.json（ver=7）该会话 34 轮，只有 4 轮有 ts[]
其余 30 轮 keys = [cacheCreate, cacheRead, first, input, last, model, msgIds, output, steps]
                                                    ↑ 没有 ts
```
旧版本扫描时写入的轮次没有 `ts[]` 字段；新代码只对新追加的行 push，
所以历史轮永远补不上。

**第二层：兜底分支用单点硬算**
```js
var t = Number(r.last) || Number(r.first);
pts.push({ t: t, out: o });     // ← 整轮 590370 tok 全压在一个时刻
```
115 个点挤在 609 秒里 → `590370 / 609 = 969 tok/s`。

### 修复
1. **缺 `ts[]` 的轮次直接跳过**，不再退回 first/last 硬算。宁可少算几轮，不给错数。
2. `CACHE_VER` 7 → 8，强制重建缓存，`ts[]` 全量补齐。

### 验证
```
全量重扫（无缓存）后：轮数 26，有 ts[] 25 个，ts 总数 838
  speedOf → {"tps":71.2,"out":448797,"activeSec":6299,"requests":838}
  ← 修复前同一会话是 969.7，修复后 71.2

node scripts/test_hist_scan.js → PASS
  新增：缺 ts[] 的轮次被跳过（out=800 而非 1300）
        全部缺 ts[] 时不出数（tps=null）
        挂机 605s 被跳过，活跃仍 10s
真浏览器 VERIFY PASS 16/16
  侧栏实测：「会话平均 838 次调用 71.2 tok/s」
```
