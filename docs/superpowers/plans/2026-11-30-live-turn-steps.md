# 侧栏顶部实时显示「主/子代理 轮次 · 步数」实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 侧栏（工作台面板）最上方、上下文占用之前，显示主代理与每个子代理的「第几轮 · 本轮第几步」，实时刷新。

**Architecture:** 数据侧新增 payload 字段 `live`（当前轮次/步数快照），来源是已有的 `h.reqUsage[crid].steps` 与 `h.subCridAgent[crid] → agent`。UI 侧在 `hud-hero` 之前插入一个 `hud-live` 区块，每 1 秒随 HUD tick 刷新。

**Tech Stack:** 原生 JS，插件注入式 UI，CDP 9333 真机验证。

**Spec:** 用户要求（2026-11-30 21:56）：「主代理子代理各自当前轮次和步数实时显示，放在侧栏账本上面这部分，不要再放在下面了，显眼直观一些。」

## Global Constraints

- 位置：必须在 `hud-hero`（上下文占用）**之前**，即侧栏最顶部
- 实时性：随 HUD 既有 1 秒 tick 刷新，不新增定时器
- 无子代理时只显示主代理一行，不留空白占位
- 子代理 >3 个时只显示最近活跃的 3 个（避免顶部被撑高）
- 复用 `esc()` / `el()`；不新增外部依赖
- `.hist.json` 不改结构（`reqUsage` 已在缓存里）

## 术语（用户是小白，界面需自解释）

- **轮次**：你说的这一句话算一轮，模型内部可能要连续调很多次工具才答完
- **步数**：这一轮里模型已经"想一步、做一步"了多少次（调一次工具算一步）

## Review Focus

- 会话刚开始、还没有任何请求时：显示「—」而不是 0 或空白
- 子代理刚启动、还没有 usage 行时：显示 `0 步`，不隐藏该 agent
- 主代理与子代理同名（如两个 software-engineer）：各自独立成行，不能合并
- 数据陈旧（HUD 超过 3 个 tick 未更新）：行内加「·」淡色标记，不显示假的"实时"

---

### Task 1: payload 提供 live 快照

**Files:**
- Modify: `ui/main_addon.js`（payload 构造处，`rounds:` 附近）

**Interfaces:**
- Consumes: `h.reqUsage[`crid`] = {steps, first, last, ...}`；`h.subCridAgent[`crid`] = agentName`；`h.requests`；`h.subAgents`
- Produces: `payload.live = { main: {turn, steps, crid, at} | null, subs: [{name, turn, steps, crid, at}] }`
  - `turn` = 该侧至今的轮次数（第几轮），`steps` = 最近一轮内的步数

- [ ] **Step 1: 写失败测试（node 直跑扫描段）**

复用 `scripts/test_hist_scan.js` 的模式，在临时脚本中断言：

```js
// 主代理连发 3 步 → live.main = {turn:1, steps:3}
// 子代理 agent-x 发 2 步 → live.subs[0] = {name:'agent-x', turn:1, steps:2}
```

- [ ] **Step 2: 跑测试确认失败**（`api.histOf` 无 `live`）

- [ ] **Step 3: 实现**

在 `h.subAgents` 聚合完成后、payload 返回前，计算：

```js
function buildLive(h, curSid) {
  // 按 crid 的最后活动时间排序，取每侧最近一轮
  var mains = [], subsMap = {};
  for (var c in h.reqUsage) {
    var r = h.reqUsage[c];
    var ag = h.subCridAgent ? h.subCridAgent[c] : null;
    var rec = { crid: c, steps: r.steps || 0, at: r.last || 0, name: ag };
    if (ag) {
      if (!subsMap[ag] || rec.at > subsMap[ag].at) subsMap[ag] = rec;
    } else {
      mains.push(rec);
    }
  }
  mains.sort(function (a, b) { return a.at - b.at; });
  var subTurns = {};
  for (var c2 in h.reqUsage) {
    var ag2 = h.subCridAgent ? h.subCridAgent[c2] : null;
    if (ag2) subTurns[ag2] = (subTurns[ag2] || 0) + 1;
  }
  var subs = [];
  for (var n in subsMap) {
    subs.push({ name: n, turn: subTurns[n] || 1, steps: subsMap[n].steps,
                crid: subsMap[n].crid, at: subsMap[n].at });
  }
  subs.sort(function (a, b) { return b.at - a.at; });
  var last = mains[mains.length - 1] || null;
  return {
    main: last ? { turn: mains.length, steps: last.steps, crid: last.crid, at: last.at } : null,
    subs: subs
  };
}
```

payload 增加 `live: buildLive(hc, cur.session_id)`。

- [ ] **Step 4: 跑测试确认通过**

- [ ] **Step 5: 提交**

---

### Task 2: 侧栏顶部渲染

**Files:**
- Modify: `ui/inject.js`（`h5.push("<div class='hud-hero'>")` 之前）
- Modify: `ui/inject.js`（CFG_DEFAULTS 加 `showLiveSteps: true`；设置面板加 chip）

**Interfaces:**
- Consumes: `d.live = {main, subs[]}`；`esc()`；`cfg()`
- Produces: `<div class="hud-live">` 内含 N 行 `<span class="hud-live-row">`

- [ ] **Step 1: 构建验证页（gen.py 已丢失，需重建最小版）**

生成一个加载 `inject.js` 的 HTML，注入 fixture payload（含 `live`），断言：

```python
ok("顶部有实时行", side.indexOf("hud-live") >= 0 or sideText.indexOf("主代理") >= 0)
ok("显示轮次与步数", /主代理.*第\\s*\\d+\\s*轮.*\\d+\\s*步/.test(sideText))
ok("子代理各一行", sideText.count("步") >= 2)
ok("位置在上下文占用之前", sideText.indexOf("轮") < sideText.indexOf("上下文占用"))
```

- [ ] **Step 2: 跑验证页确认失败**

- [ ] **Step 3: 实现渲染**

在 `h5.push("<div class='hud-hero'>")` 之前插入：

```js
// 实时进度：这是使用者最关心的"现在到哪了"，放在最顶上
if (cfg("showLiveSteps", true) && d.live) {
  var lv = d.live;
  var rowsL = [];
  if (lv.main) {
    rowsL.push("<div class='hud-live-row'><span class='hud-live-k'>主代理</span>"
      + "<span class='hud-live-v'>第 " + lv.main.turn + " 轮</span>"
      + "<span class='hud-live-s'>" + lv.main.steps + " 步</span></div>");
  }
  (lv.subs || []).slice(0, 3).forEach(function (a) {
    var nm = a.name.length > 14 ? a.name.slice(0, 14) + "…" : a.name;
    rowsL.push("<div class='hud-live-row'><span class='hud-live-k'>" + esc(nm) + "</span>"
      + "<span class='hud-live-v'>第 " + a.turn + " 轮</span>"
      + "<span class='hud-live-s'>" + a.steps + " 步</span></div>");
  });
  if (rowsL.length) {
    h5.push("<div class='hud-live' title='轮次：你说的每句话算一轮；步数：这一轮里模型调工具的累计次数'>"
      + rowsL.join("") + "</div>");
  }
}
```

CSS（加到 inject.js 的样式段）：`.hud-live{...}` 三列布局，主代理行加粗。

- [ ] **Step 4: 跑验证页确认通过**

- [ ] **Step 5: 边界：无 live / 无子代理 / 4 个子代理（只显示 3）**

- [ ] **Step 6: 同步 + 全套 + 提交**

- [ ] **Step 7: CDP 9333 真机验证**

Expected: 侧栏最上方出现 `主代理 第 N 轮 X 步`，有子代理时下方多行。

---

### Task 3: 文档

- [ ] FEATURES.md 记录新增字段与位置
- [ ] README 表格加行
- [ ] 提交