# 侧栏显示主/子代理 Token 数额 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 侧栏直接显示「主代理 / 子代理」各自的 token 具体数额，不用点开账本抽屉。

**Architecture:** 数据侧 `tokens.main` 与 `tokens.sub` 已存在（v7 缓存，已实测可用），本次只改 `ui/inject.js` 的侧栏渲染：新增一个标签行，显示两侧的绝对数值（`主 231.41M / 子 351.76M`），百分比放悬浮提示。新增配置开关 `showMainSubSplit`（默认 true）。

**Tech Stack:** 原生 JS（无框架），插件注入式 UI，Chromium 渲染验证。

**Spec:** 用户要求（2026-11-29 23:10）：「A，不止要显示百分比，要把具体数额贴上，方便直观。」

## Global Constraints

- 配置项默认值集中在 `ui/inject.js` 的 `CFG_DEFAULTS` 对象（约 150-245 行），新增项必须同时加进 `CFG_DEFAULTS` 和设置面板 `chip(...)`
- 数值格式化统一用既有 `tok(n)`（1e6→`2.31M`，1e3→`123k`），不新写格式化函数
- 文案用中文，术语首次出现要给通俗解释（用户是小白）
- 无子代理时（`sub.requests === 0`）不显示「子 XXX」，只显示主代理，避免出现「子 0」
- `.hist.json` 版本不动（无数据结构变更）

## Review Focus

- 子代理为 0 的会话：不能显示「子 0」或空白标签
- 数值极大时（>1G）：`tok()` 输出 `1234.56M` 而非 `1.23G`，需确认不会撑破侧栏宽度
- 配置关闭时：完全不出现在 DOM 里（不是隐藏）

---

### Task 1: 侧栏显示主/子 token 数额

**Files:**
- Modify: `ui/inject.js`（CFG_DEFAULTS 区加开关；`addSide` 区加渲染）

**Interfaces:**
- Consumes: `d.tokens.main` = `{input, output, cacheRead, cacheCreate, requests}`；`d.tokens.sub` 同构；`tok(n)` 返回短格式字符串
- Produces: 侧栏一个 `span.hud-tag`，文本形如 `主 231.41M / 子 351.76M`

- [ ] **Step 1: 在验证页写失败断言**

在 `C:\Users\39681\AppData\Local\Temp\wb-hud-verify\gen.py` 的断言列表加：

```python
ok("侧栏显示主代理数额（1.00M）", side.indexOf("主 1.00M") >= 0, side.slice(0, 400));
ok("侧栏显示子代理数额（5.01M）", side.indexOf("子 5.01M") >= 0, side.slice(0, 400));
ok("侧栏不再只有总数", side.indexOf("主 ") >= 0 and side.indexOf("子 ") >= 0, side.slice(0, 400));
```

- [ ] **Step 2: 跑验证页确认失败**

Run: `python gen.py && 浏览器打开 http://127.0.0.1:8771/index.html`
Expected: FAIL，`fails` 含上述三条

- [ ] **Step 3: 加配置开关**

在 `CFG_DEFAULTS` 中 `showSessionTokens: false,` 后加一行：

```js
showMainSubSplit: true,        // 侧栏直接显示主/子代理 token 数额
```

在设置面板 `chip("showSessionTokens", ...)` 附近加：

```js
chip("showMainSubSplit", "主/子分栏", "侧栏直接显示主代理、子代理各自消耗的 token 数额。"),
```

- [ ] **Step 4: 实现侧栏渲染**

在 `if (cfg("showSessionTokens", false))` 这一段之后插入：

```js
if (cfg("showMainSubSplit", true) && t.main && t.input) {
  var mt = (t.main.input || 0) + (t.main.output || 0);
  var st = t.sub && t.sub.requests ? (t.sub.input || 0) + (t.sub.output || 0) : 0;
  var pctOf = function (v) { return t.input ? (v * 100 / t.input).toFixed(1) + "%" : "—"; };
  var txt = st ? ("主 " + tok(mt) + " / 子 " + tok(st)) : ("主 " + tok(mt));
  var tip = "主代理（你直接对话的那个）：" + tok(mt)
    + "\n  输入 " + tok(t.main.input) + "（占 " + pctOf(t.main.input) + "）"
    + "\n  输出 " + tok(t.main.output)
    + "\n  请求 " + (t.main.requests || 0) + " 次";
  if (st) {
    tip += "\n\n子代理（派出去干活的）：" + tok(st)
      + "\n  输入 " + tok(t.sub.input) + "（占 " + pctOf(t.sub.input) + "）"
      + "\n  输出 " + tok(t.sub.output)
      + "\n  请求 " + t.sub.requests + " 次"
      + "\n\n合计 " + tok(t.input + t.output) + "（主 + 子）";
  }
  addSide(txt, tip);
}
```

- [ ] **Step 5: 跑验证页确认通过**

Run: `python gen.py` → 浏览器打开 → 读 `document.title`
Expected: `VERIFY PASS n/n`，且 `fails` 为空

- [ ] **Step 6: 同步仓库并跑全套**

```bash
cd "C:/Users/39681/WorkBuddy/装新工具/wb-hud"
cp "<plugin>/ui/inject.js" ui/inject.js
node --check ui/inject.js
python -m ruff check . --output-format=concise
python tools/test_billing.py
node scripts/test_hist_scan.js
git add -A && git commit -m "feat(ui): 侧栏直接显示主/子代理 token 数额" && git push origin main
```

- [ ] **Step 7: CDP 9333 真机验证**

临时锚定到技术设计7，读侧栏标签文本。
Expected: 出现 `主 231.72M / 子 353.62M`

---

### Task 2: 补文档

**Files:**
- Modify: `FEATURES.md`、`README.md`

- [ ] **Step 1: FEATURES.md 追加一节**

说明：侧栏新增 `<开关名>`，显示 `主 X / 子 Y`，百分比在悬浮提示里；给技术设计7 的实测数值作为样例。

- [ ] **Step 2: README 表格加一行**

在「侧栏·子代理」那行后加：`| 侧栏·Token 拆分 | 主 X / 子 Y 的具体数额，悬浮看输入/输出/请求数明细 |`

- [ ] **Step 3: 提交**

```bash
git add -A && git commit -m "docs: 记录侧栏主/子 token 拆分" && git push origin main
```