# 会话全局平均吞吐（对齐 dsh 口径）实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 侧栏显示「本会话全局平均 tok/s」，口径对齐 dsh 系插件（`dsh-tokstat` / `dsh-simple-tps`），删掉上一版按轮次/按请求扣固定开销的复杂逻辑。

**Architecture:** `tok/s = 总输出 token ÷ 活跃时长`。活跃时长 = 相邻请求间隔 ≤ 60 秒的间隔之和（剔除挂机空闲）。不做分轮、不扣固定开销、不分主/子（用户明确要"一个会话的全局平均"）。

**Tech Stack:** 原生 JS，真浏览器验证，CDP 9333 真机核对。

**Spec:** 用户要求（2026-12-03 22:50）：「去参考 dsh 等 harness 怎么做的这个 tok 计算，不是说按每轮隔断和区分，要的是一个会话的全局平均 tok 吞吐速度，就这即可。」

## 参考口径（外部依据，已核实原文）

| 项目 | TPS 定义（原文） |
|---|---|
| `@kongjianguan/dsh-tokstat` | 「TPS：输出 Tokens / 解码秒数」 |
| `flyxiu/dsh-simple-tps` | 「按 token 加权，即输出 token 总数除以解码总时长（各步消息完成时刻减首 token 时刻）。逐步平均会让短而快的步骤权重偏高，故不采用」 |
| `TINGOD2006/dsh-tps` | 「Average t/s — session-wide average since the first token」 |

**三者共同点：全局加权平均，不是逐步平均，不是分轮。**

## 我们的数据约束（实测）

```
日志 type 分布：session-meta / message / file-history-snapshot / reasoning / function_call / function_call_result
含 "stream" 或 "dt" 的行数：0
```

→ **拿不到首 token 时刻，无法像 dsh 那样精确算「解码时间」。** 只能用活跃时长近似。

## 三口径实测（会话 763f286a，1029 请求、533,855 输出 token）

| 口径 | 时长 | 结果 |
|---|---|---|
| 全会话首末跨度 | 607,250 s（跨 7 天） | **0.88 tok/s** ← 被挂机主导，不可用 |
| 剔除 >60s 空闲 | 7,668 s | **69.62 tok/s** ← 采用 |
| 按请求扣 3.75s（上一版） | 603,391 s | 0.88 tok/s ← 同样被跨度主导 |

## Global Constraints

- 只保留一个数：`本会话 69.6 tok/s`，不分主/子、不分轮次
- 空闲阈值默认 60 秒（相邻请求间隔中位数实测 6.22s，60s 已很宽松）
- 样本 < 2 条或活跃时长 ≤ 0 时显示 `—`
- 删除 `ttftMs` 相关逻辑与常量（不再扣固定开销）
- 复用 `rounds[]`，不新增扫描

## Review Focus

- 会话挂机几小时后回来：不得让数字暴跌（这正是剔除空闲要解决的）
- 只有 1 条请求：显示 `—`，不是 0 也不是 Infinity
- 子代理请求：计入会话总数（用户要全局，不拆分）
- 上一版的 `speed.main/sub` 结构变化会影响 inject.js，必须同步改，不能留下读 `.main.tps` 的旧代码

---

### Task 1: 重写 speedOf 为全局平均

**Files:**
- Modify: `ui/main_addon.js`（`speedOf` 整体替换；删除 `TTFT_MS`）
- Test: `scripts/test_hist_scan.js`

**Interfaces:**
- Consumes: `h.reqUsage[crid] = {output, first, last, ...}`
- Produces: `payload.speed = {tps, out, activeSec, requests, idleGapMs}`（扁平结构，不再分 main/sub）

- [ ] **Step 1: 改失败测试**（新结构：扁平；验证剔除空闲）

```js
// 3 次请求，间隔 5s、5s（活跃 10s），输出 1000 → 100 tok/s
const sp1 = api.speedOf(mkSpeedHist([...]));
ok("全局平均 tps = 100", Math.abs(sp1.tps - 100) < 1);
// 中间插入 1 小时挂机 → 活跃时长不变，tps 仍是 100
ok("挂机不计入分母", Math.abs(sp2.tps - 100) < 1);
```

- [ ] **Step 2: 跑测试确认失败**

- [ ] **Step 3: 实现**

```js
// 会话全局平均吞吐：tok/s = 总输出 ÷ 活跃时长。
// 口径对齐 dsh 系插件（dsh-tokstat「输出/解码秒数」、dsh-simple-tps「按 token 加权」）。
// 我们的日志没有首 token 时刻（实测 stream/dt 行数 = 0），无法算纯解码时间，
// 因此用「相邻请求间隔 ≤ 阈值」的活跃时长近似 —— 必须剔除挂机，
// 否则一个开了 7 天的会话会算出 0.88 tok/s（实测），完全没法看。
function speedOf(h, idleGapMs) {
  var gap = (idleGapMs == null || !isFinite(idleGapMs) || idleGapMs <= 0) ? 60000 : idleGapMs;
  var empty = { tps: null, out: 0, activeSec: 0, requests: 0, idleGapMs: gap };
  if (!h || !h.reqUsage) return empty;
  var pts = [];
  for (var c in h.reqUsage) {
    if (!Object.prototype.hasOwnProperty.call(h.reqUsage, c)) continue;
    var r = h.reqUsage[c];
    var o = r && r.output;
    if (typeof o !== "number" || !isFinite(o) || o <= 0) continue;
    var t = Number(r.last) || Number(r.first);
    if (!isFinite(t) || !t) continue;
    pts.push({ t: t, out: o });
  }
  if (pts.length < 2) return empty;
  pts.sort(function (a, b) { return a.t - b.t; });
  var out = 0, activeMs = 0;
  for (var i = 0; i < pts.length; i++) {
    out += pts[i].out;
    if (i) {
      var d = pts[i].t - pts[i - 1].t;
      if (d > 0 && d <= gap) activeMs += d;   // 超过阈值视为挂机，不计入
    }
  }
  var sec = activeMs / 1000;
  if (sec <= 0) return { tps: null, out: out, activeSec: 0, requests: pts.length, idleGapMs: gap };
  var tps = out / sec;
  return {
    tps: (isFinite(tps) && tps > 0) ? Math.round(tps * 10) / 10 : null,
    out: out, activeSec: Math.round(sec), requests: pts.length, idleGapMs: gap
  };
}
```

- [ ] **Step 4: 跑测试确认通过**

---

### Task 2: 界面改为单个全局读数

- [ ] 侧栏 live 区显示 `会话平均 69.6 tok/s`（tooltip 说明口径与剔除空闲）
- [ ] 删除读 `speed.main.tps` 的旧代码路径
- [ ] 验证页 fixture/断言同步
- [ ] 真浏览器 PASS + CDP 9333 真机

---

### Task 3: 文档对齐

- [ ] README 把「为什么要扣固定开销」一节改写为「口径与 dsh 对齐」，贴三口径实测表
- [ ] FEATURES.md 记录口径变更理由（含 0.88 tok/s 的反例）
- [ ] 提交推送