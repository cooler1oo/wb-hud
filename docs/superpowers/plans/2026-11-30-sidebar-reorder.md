# 侧栏重排：token 消耗上顶、上下文占用下沉 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 侧栏顺序改为「实时轮次步数 → 主/子代理 token 消耗与各 agent 明细 → 费用 → 子代理分区 → 杂项 → 上下文占用（最底）」。

**Architecture:** 现状所有行都往同一个 `#wb-side-tags` 容器里 `appendChild`，所以不能靠"移动某块"实现，必须**按语义拆成独立的容器**：`addSide()` 的行里只有主/子 token 几行要上顶，杂项（模型名、缓存命中、压缩、启动目录…）留在原处。做法是把这几行改成写入新容器 `#wb-side-tokens`，该容器在 `h5` 里的位置排在 `hud-rows`（费用）之前。

**Tech Stack:** 原生 JS（inject.js）+ inject.css，真浏览器验证（tools/gen_verify_page.py）。

**Spec:** 用户要求（2026-11-30 22:19）：「把侧边栏的上下文显示放在最底，然后把底部的子代理主代理 token 消耗放在顶上来。」

## Global Constraints

- 只改 `ui/inject.js` + `ui/inject.css`，不动主进程与数据结构
- 复用既有 `addSide` 的样式类 `hud-tag`，新容器只加布局样式，不新增配色
- 上下文占用块（`hud-hero`）必须移动到 `hud-tags` 之后，仍是"大数字"样式不变
- 无子代理时只显示「主 X」，不出现「子 0」
- 每个位置的说明性 tooltip 保持原文案，不改措辞

## Review Focus

- 杂项行（模型、缓存命中、压缩、启动目录）不能被一起带到顶部 —— 这是本次最容易犯的错
- 上下文占用移到底后，`hud-hero` 的 `.warn/.danger` 配色仍要生效
- 侧栏高度不足时（mini 模式）顺序错乱不能导致内容重叠
- 自定义行 `customLine` 位置仍按其配置生效，不因重排失效

---

### Task 1: 拆出 token 容器并重排侧栏

**Files:**
- Modify: `ui/inject.js:976-1110`（`h5` 构建段）、`:1126-1131`（`addSide`）、`:979-1019`（live + hero）
- Modify: `ui/inject.css`（新增 `.hud-subtokens` 布局）

**Interfaces:**
- Consumes: `d.tokens.main` / `d.tokens.sub` / `d.subAgents[]` / `d.live`
- Produces: DOM 顺序 `hud-live` → `hud-subtokens` → `hud-rows` → 子代理 → `hud-tags` → `hud-hero`

- [ ] **Step 1: 验证页加顺序断言（先红）**

在 `tools/gen_verify_page.py` 的断言段加：

```python
ok("token 消耗在费用之前", sideText.index("主 1.00M") < sideText.index("本会话"))
ok("上下文占用在最底", sideText.index("上下文占用") > sideText.index("子代理 · 2 个"))
ok("杂项不被带到顶部", sideText.index("缓存命中") > sideText.index("上下文占用") or sideText.index("缓存命中") < sideText.index("主 1.00M"))
```

- [ ] **Step 2: 跑验证页确认失败**

Run: `python tools/gen_verify_page.py` → 浏览器读 title
Expected: `VERIFY FAIL`，上述项失败

- [ ] **Step 3: 实现**

1. `h5` 里在 `hud-live` 之后插入 `<div class="hud-subtokens" id="wb-side-tokens"></div>`
2. `addSide` 增加可选参数 `box`：`function addSide(text, tip, box)`，默认 `sideTagsBox`
3. 主/子 token 那两段（`showMainSubSplit` 与 agent 明细）改传 `sideTokensBox`
4. `hud-hero` 整块从 `h5` 头部移到 `hud-tags` 之后
5. 渲染完成后取 `sideTokensBox = sideBody.querySelector("#wb-side-tokens")`

- [ ] **Step 4: 跑验证页确认通过**

- [ ] **Step 5: 边界**

无子代理 / 无 live / mini 模式下顺序仍正确

- [ ] **Step 6: 全套 + 提交**

- [ ] **Step 7: CDP 9333 真机验证（需装补丁）**

---

### Task 2: 文档

- [ ] FEATURES.md 记录新顺序与理由
- [ ] 提交