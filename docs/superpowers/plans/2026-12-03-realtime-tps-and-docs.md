# 实时 tok/s 吞吐 + README/插件说明更新 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 侧栏显示「本轮真实生成速度（tok/s）」，并在 README / plugin.json 里把新增能力与准确数字补齐。

**Architecture:** 速度不能直接用请求间隔算——实测证明每次请求有约 3.75s 固定开销（网络+排队+首 token），直接用会让小请求显示 27 tok/s、大请求 161 tok/s，同一模型差 6 倍。正确做法是**扣掉固定开销后的纯生成速度**：`tps = Σoutput / (Σelapsed − N × 3.75s)`，固定开销由历史样本线性拟合得出并写进常量（可用配置覆盖）。

**Tech Stack:** 原生 JS（main_addon.js 计算 + inject.js 渲染），真浏览器验证（tools/gen_verify_page.py），CDP 9333 真机核对。

**Spec:** 用户要求（2026-12-03 22:41）：「能否实时计算 tok/s 吞吐速度？另外记得更新 gh 仓库插件的 readme 和插件说明文本，有人为我们的项目点了 star。」

## 关键事实（实测，来自 763f286a 会话 897 个样本）

```
分桶中位： 0-100tok→3.49s(表面27.2)  100-300→3.87s(44.7)  300-600→4.96s(86.0)
          600-1200→6.55s(126.1)     1200+→10.85s(161.1)
线性拟合：耗时(s) = 3.751 + 0.00440 × 输出tok
  → 固定开销 ≈ 3.75 s
  → 纯生成速度 ≈ 227 tok/s
```

**结论：表面 tok/s 随请求大小单调上升 = 固定开销被摊薄的特征，不能作为"模型速度"展示。**

## Global Constraints

- 固定开销常量命名 `TTFT_MS_DEFAULT = 3750`，可由配置 `ttftMs` 覆盖（用户网络不同）
- 分母 ≤ 0 或样本不足时显示 `—`，不显示 `Infinity`/负数
- 只统计「有 outputTokens 的请求」，且单请求耗时在 200ms–120s 内的样本（剔除离群）
- 复用 `rounds[]`（已含 output/first/last），不新增扫描逻辑
- README 数字必须与实际一致：回归项数、功能列表以当前代码为准

## Review Focus

- 极短会话（只有 1 个请求、耗时 < 固定开销）：分母为负 → 必须显示 `—`，不能显示负数或天文数字
- 子代理请求也计入速度：应分主/子两侧算，不混在一起（与 token 分栏口径一致）
- 长空闲后的首个请求：间隔包含空闲时间，必须被 120s 上限剔除
- README 里的「39 项 / 34 项」是陈旧数字（实际 42 项），必须改成实际值

---

### Task 1: 主进程计算 tok/s

**Files:**
- Modify: `ui/main_addon.js`（`liveOf` 附近新增 `speedOf`，payload 增加 `speed`）
- Test: `scripts/test_hist_scan.js`

**Interfaces:**
- Consumes: `h.reqUsage[crid] = {steps, first, last, output, ...}`；`h.subCridAgent[crid]`
- Produces: `payload.speed = { main: {tps, out, ms, n} | null, sub: {...} | null, ttftMs }`

- [ ] **Step 1: 写失败测试**

```js
// 主代理 2 次请求：out 500+500，跨度刚好比 2×TTFT 多 4s → 应为 1000/4 = 250 tok/s
const sp = api.speedOf(h3, 3750);
ok("speed.main 存在", !!sp.main);
ok("扣除固定开销后 tps = 250", Math.abs(sp.main.tps - 250) < 1);
ok("极短会话分母为负时 tps = null", api.speedOf(hTiny, 3750).main.tps === null);
```

- [ ] **Step 2: 跑测试确认失败**（`speedOf` 未定义）

- [ ] **Step 3: 实现 `speedOf(h, ttftMs)`**

```js
// 为什么扣 TTFT：一次请求耗时 = 网络往返 + 排队 + 首 token + 生成。
// 实测（897 样本）拟合 耗时 ≈ 3.75s + 输出/227，若直接 output/elapsed，
// 小请求会被 3.75s 拖到 27 tok/s、大请求 161 tok/s，同一模型差 6 倍。
function speedOf(h, ttftMs) {
  if (!h || !h.reqUsage) return { main: null, sub: null, ttftMs: ttftMs };
  var ttft = (ttftMs == null ? 3750 : ttftMs) / 1000;
  var acc = { main: { out: 0, ms: 0, n: 0 }, sub: { out: 0, ms: 0, n: 0 } };
  for (var c in h.reqUsage) {
    var r = h.reqUsage[c];
    if (!r || !r.output) continue;
    var span = (r.last || 0) - (r.first || 0);
    if (span <= 200 || span > 120000) continue;      // 剔除离群与无意义样本
    var side = (h.subCridAgent && h.subCridAgent[c]) ? "sub" : "main";
    acc[side].out += r.output;
    acc[side].ms += span / 1000;
    acc[side].n += 1;
  }
  var out = { ttftMs: ttftMs == null ? 3750 : ttftMs };
  for (var k in acc) {
    var a = acc[k];
    if (!a.n) { out[k] = null; continue; }
    var gen = a.ms - a.n * ttft;
    out[k] = {
      out: a.out, ms: Math.round(a.ms * 1000), n: a.n,
      tps: gen > 0.05 ? Math.round(a.out / gen * 10) / 10 : null
    };
  }
  return out;
}
```

payload 增加 `speed: speedOf(HIST[String(cur.session_id)], _ttftMs())`。

- [ ] **Step 4: 跑测试确认通过**

- [ ] **Step 5: 提交**

---

### Task 2: 侧栏渲染速度

**Files:**
- Modify: `ui/inject.js`（`hud-live` 块内加一行速度）
- Modify: `tools/gen_verify_page.py`（fixture 加 `speed`，断言）

- [ ] **Step 1: 验证页加失败断言**（`主代理 第 12 轮 7 步 · 218.5 tok/s`）

- [ ] **Step 2: 跑验证页确认失败**

- [ ] **Step 3: 实现**

在 live 行的 `步数` 之后追加：

```js
var _sp = d.speed || {};
// 速度放主代理行末尾：这是"现在快不快"的直接读数
if (_sp.main && _sp.main.tps != null) {
  rowsL[0] = rowsL[0].replace("</div>",
    "<span class='hud-live-tps'>" + _sp.main.tps.toFixed(1) + " tok/s</span></div>");
}
```

CSS 加 `.hud-live-tps`（等宽、次要色、不换行）。tooltip 说明：已扣除约 3.75s 固定开销。

- [ ] **Step 4: 跑验证页确认通过**（含 `tps=null` 时不显示）

- [ ] **Step 5: 真机 CDP 9333 核对**

- [ ] **Step 6: 提交**

---

### Task 3: README 与插件说明更新

**Files:**
- Modify: `README.md`（功能表、回归项数、目录说明）
- Modify: `.codebuddy-plugin/plugin.json`（version 1.1.0 → 1.2.0，description 补新能力）

- [ ] **Step 1: 修正陈旧数字**：`39 项`→`42 项`、`34 项`→`42 项`
- [ ] **Step 2: 功能表补 4 行**：实时轮次/步数、tok/s、主/子 token 拆分、压缩 vs 重建
- [ ] **Step 3: 新增「为什么不用请求间隔算 tok/s」一节**，贴分桶实测表
- [ ] **Step 4: plugin.json 升级版本与描述**
- [ ] **Step 5: 提交**

---

### Task 4: 用 doubt-driven-development 复核

- [ ] 固定开销 3.75s 是否适用于其他用户/网络？
- [ ] 227 tok/s 与 provider 标称是否矛盾？
- [ ] README 是否还有未验证的陈述？