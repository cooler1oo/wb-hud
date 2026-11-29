# 侧栏子代理 token 细分到每个 agent 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 侧栏的「子代理」部分按每个 agent 分别显示 token 数额（而非只给一个子代理合计），一眼看出哪个 agent 吃掉最多。

**Architecture:** 数据侧无改动——`d.subAgents[]` 已含每个 agent 的 `name/input/output/files/turns/ms/fee/tools`（CDP 实测 3 个）。只改 `ui/inject.js` 侧栏渲染：保留 `主 X / 子 Y` 一行作为概览，其下按 agent 展开各行 `名称  Z tok`。

**Tech Stack:** 原生 JS，插件注入式 UI，Chromium 渲染验证。

**Spec:** 用户要求（2026-11-29 23:16）：「子代理很多时候不止一个，所以子代理这边显示粒度需要细分到具体某个子代理这个层面。」

## Global Constraints

- 数值格式化统一用既有 `tok(n)`，不新写
- 子代理 >4 个时只列前 4（按 token 降序），最后一行显示「其余 N 个 合计 X」
- 无子代理时（`subAgents.length === 0`）保持现状：只显示 `主 X`
- 每个 agent 行的悬浮提示必须给：token 占会话比例、文件数、轮次、时长、费用
- 复用已有开关 `showMainSubSplit`（默认 true），不新增配置项
- 不新建 CSS class，复用 `addSide()` 的 `hud-tag`

## Review Focus

- 子代理只有 1 个时：不应出现「其余 0 个」
- 子代理 >4 个时：第 5 个及以后必须被汇总，不能静默丢失
- agent 名过长（如 `software-product-manager`，24 字符）：侧栏宽度 233px，需截断到 18 字符加省略号
- 某 agent token 为 0：仍应显示（说明它被派发过但没消耗），不能过滤掉

---

### Task 1: 侧栏按 agent 细分 token

**Files:**
- Modify: `ui/inject.js`（`showMainSubSplit` 渲染块，约 1222-1244 行）

**Interfaces:**
- Consumes: `d.subAgents[]`，每项 `{name, input, output, files, turns, ms, fee, tools}`；`tok(n)`；`fmtDur(ms)`；`esc(s)`
- Produces: 每个 agent 一个 `span.hud-tag`

- [ ] **Step 1: 验证页加失败断言**

在 `gen.py` 断言区（`侧栏同时有主与子两个数` 之后）加：

```python
ok("侧栏按 agent 细分：architect 行", side.indexOf("software-architect 183.24M") >= 0, side.slice(0, 520));
ok("侧栏按 agent 细分：engineer 行", side.indexOf("software-engineer 78.10M") >= 0, side.slice(0, 520));
```

（数值来自验证页 fixture：architect input 106,825,848 + output 409,919；engineer 76,861,231 + 234,388，用 `tok()` 格式化后核对）

- [ ] **Step 2: 跑验证页确认失败**

Run: `python gen.py` → 看 `document.title`
Expected: `VERIFY FAIL 2/n`

- [ ] **Step 3: 实现按 agent 展开**

在 `showMainSubSplit` 块内、`addSide(_txt, _tip)` 之后追加：

```js
// 子代理细分：谁最贵一眼看出来。超过 4 个只列前 4，其余汇总，避免侧栏被撑爆
var _sa = (d.subAgents || []);
if (_sa.length > 1) {
  var _show = _sa.slice(0, 4);
  var _rest = _sa.slice(4);
  _show.forEach(function (a) {
    var _tk = (a.input || 0) + (a.output || 0);
    var _nm = a.name.length > 18 ? a.name.slice(0, 18) + "…" : a.name;
    var _p = t.input ? (_tk * 100 / t.input).toFixed(1) + "%" : "—";
    addSide(_nm + " " + tok(_tk),
      "子代理：" + a.name
      + "\ntoken " + tok(_tk) + "，占会话 " + _p
      + "\n  输入 " + tok(a.input) + " / 输出 " + tok(a.output)
      + "\n文件 " + (a.files || 0) + " 个 · 请求 " + (a.turns || 0) + " 次 · 时长 " + fmtDur(a.ms)
      + (a.fee ? "\n费用 ¥" + a.fee.toFixed(2) : ""));
  });
  if (_rest.length) {
    var _rs = _rest.reduce(function (n, a) { return n + (a.input || 0) + (a.output || 0); }, 0);
    addSide("其余 " + _rest.length + " 个 " + tok(_rs), "子代理合计（未逐个列出）");
  }
}
```

- [ ] **Step 4: 跑验证页确认通过**

Run: `python gen.py` → `Expected: VERIFY PASS n/n`

- [ ] **Step 5: 边界用例（node 直跑渲染逻辑）**

覆盖：1 个 agent（不出现「其余」）、5 个 agent（前 4 + 「其余 1 个」）、名 24 字符（截断加 …）、token 为 0 的 agent（仍显示）。

- [ ] **Step 6: 同步 + 全套检查 + 提交**

```bash
cp "<plugin>/ui/inject.js" ui/inject.js
node --check ui/inject.js
python -m ruff check . --output-format=concise
python tools/test_billing.py
node scripts/test_hist_scan.js
git add -A && git commit -m "feat(ui): 侧栏子代理 token 细分到每个 agent" && git push origin main
```

- [ ] **Step 7: CDP 9333 真机验证技术设计7**

Expected: 侧栏出现三行
`software-architect 174.03M` / `software-engineer 163.08M` / `software-product-manager 16.52M`

---

### Task 2: 文档

- [ ] **Step 1: FEATURES.md 追加一节**，记录细分规则（前 4 + 其余汇总）、实测三行数值
- [ ] **Step 2: README 表格更新**「侧栏·子代理」行，说明已按 agent 显示 token
- [ ] **Step 3: 提交**