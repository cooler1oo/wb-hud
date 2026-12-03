#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成真浏览器渲染验证页：把真实的 ui/inject.js 放进最小 DOM 壳，用 __wbHud 桩驱动。

为什么必须用浏览器：改 UI 后「代码看起来对但界面没出来」是最常见的失败模式，
只做代码切片验证不算数——要让 inject.js 自己跑完 boot()，再读 #wb-hud-side 的真实 DOM。

用法：
    python tools/gen_verify_page.py
    # 浏览器打开 .verify/index.html，读 document.title：
    #   VERIFY PASS n/n   或   VERIFY FAIL k/n :: 失败项名
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
OUT = os.path.join(PLUGIN, ".verify", "index.html")
OUT_NOSUB = os.path.join(PLUGIN, ".verify", "nosub.html")
OUT_NOSPEED = os.path.join(PLUGIN, ".verify", "nospeed.html")

PAYLOAD = {
    "session": {
        "id": "verify-0000-0000-0000-000000000000", "title": "渲染验证",
        "used": 379000, "size": 1000000, "percent": 37.9,
        "fee": 16.60, "credit": 0, "unit": "fee", "mixed": False,
        "updated": 1796000000000, "started": 1796000000000, "compactions": 0,
        "ctxDrops": [{"from": 450629, "to": 307301, "pct": 31.81, "t": 1795999400000}],
        "modelList": ["deepseek-v4.1-flash-1017"],
    },
    "sessionSource": "route", "anchored": "",
    "tokens": {
        "input": 184687079, "output": 645307, "total": 185332386,
        "cacheRead": 574740000, "cacheCreate": 0, "requests": 2232,
        "main": {"input": 1000000, "output": 1000, "cacheRead": 900000,
                 "cacheCreate": 0, "requests": 667},
        "sub": {"input": 183687079, "output": 644307, "cacheRead": 346472576,
                "cacheCreate": 0, "requests": 1565},
        "subFiles": 3,
    },
    "live": {
        "main": {"turn": 12, "steps": 7, "crid": "v-main", "at": 1796000000000},
        "subs": [
            {"name": "software-architect", "turn": 2, "steps": 5,
             "crid": "v-a", "at": 1795999999000},
            {"name": "software-engineer", "turn": 1, "steps": 3,
             "crid": "v-b", "at": 1795999940000},
        ],
    },
    "speed": {"tps": 71.2, "out": 448797, "activeSec": 6299, "requests": 838, "idleGapMs": 60000},
    "subAgents": [
        {"name": "software-architect", "files": 2, "input": 106825848, "output": 409919,
         "turns": 13, "ms": 5400000, "fee": 12.34,
         "tools": [{"name": "Bash", "n": 221}]},
        {"name": "software-engineer", "files": 1, "input": 76861231, "output": 234388,
         "turns": 3, "ms": 1272000, "fee": 5.67,
         "tools": [{"name": "Edit", "n": 68}]},
    ],
    "byModel": [], "weeks": [], "months": [], "days": [], "sessions": [],
    "blocks": [], "byProject": [], "byProjectFee": [], "byAgent": [],
    "tools": [], "agents": [], "todos": [],
    "total": 317, "today": 33.92, "week": 33.92, "month": 317,
    "feeTotal": 353, "feeToday": 33.92, "feeWeek": 33.92, "feeMonth": 353,
    "feeByModel": {}, "feePlatformTotal": 340, "pricing": {},
    "durationMs": 3600000, "model": "deepseek-v4.1-flash-1017",
    "provider": "", "thought": "high", "mode": "craft", "user": "",
    "appVersion": "5.9.2", "mcp": [], "skills": [], "git": None,
    "mem": {}, "rounds": [], "sessionList": [], "scanPending": 0,
    "rowsCapped": False, "at": 1796000000000,
}

HTML = r"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>wb-hud verify</title>
<style id="inject-css"></style>
<style>
  html,body{margin:0;height:100%;background:#0f1218;color:#e6e9f0;
    font-family:system-ui,-apple-system,"Segoe UI",sans-serif}
  #shell{display:flex;height:100%}
  #sb{width:262px;flex:0 0 262px;background:#12151c;border-right:1px solid #232833;height:100%}
  #main{flex:1 1 auto;padding:24px}
</style></head>
<body>
<div class="conversation-shell">
  <div class="cb-sidebar-nav__content" id="sb"></div>
  <div class="conversation-shell__main" id="main">
    <div class="cr-message-list-viewport" id="vp" style="position:relative;height:400px">
      <div class="cr-message-list cr-message-list--virtual" id="ml" style="margin-left:240px">&nbsp;</div>
    </div>
    <div class="conversation-input-area"><div class="conversation-input-area__slots-region" id="slot"></div></div>
  </div>
</div>
<script>
window.__PAYLOAD__ = __PAYLOAD_JSON__;
window.__wbHud = {
  state: function () { return Promise.resolve(window.__PAYLOAD__); },
  diag: function () { }, exec: function () { return Promise.resolve({}); },
  setTz: function () { }, setWeek: function () { }, setPricing: function () { }
};
document.getElementById('inject-css').textContent = __CSS_JSON__;
if (location.search.indexOf('mini=1') >= 0) localStorage.setItem('wb.hud.mode', 'mini');
if (location.search.indexOf('extra=1') >= 0) localStorage.setItem('wb.hud.extra', '1');
</script>
<script>__INJECT_JS__</script>
<script>
window.__VERIFY__ = [];
function ok(n, p, d) { window.__VERIFY__.push({ name: n, pass: !!p, detail: String(d == null ? '' : d) }); }
(async function () {
  var t0 = Date.now();
  while (Date.now() - t0 < 8000) {
    if (document.querySelector('#wb-hud-side')) break;
    await new Promise(function (r) { setTimeout(r, 150); });
  }
  await new Promise(function (r) { setTimeout(r, 1500); });
  var sideEl = document.querySelector('#wb-hud-side');
  var side = sideEl ? (sideEl.innerText || '').replace(/\s+/g, ' ') : '';
  var barEl = document.querySelector('#wb-hud');
  var bar = barEl ? (barEl.innerText || '').replace(/\s+/g, ' ') : '';
  try {
    ok('侧栏已挂载', !!sideEl, side.slice(0, 120));
    ok('顶部有 hud-live 区块', !!document.querySelector('#wb-hud-side .hud-live'), side.slice(0, 160));
    ok('显示主代理轮次', /主代理/.test(side) && /第\s*12\s*轮/.test(side), side.slice(0, 200));
    ok('显示主代理步数', /主代理[\s\S]{0,40}7\s*步/.test(side), side.slice(0, 220));
    ok('子代理各成一行', side.indexOf('software-archi') >= 0, side.slice(0, 300));
    ok('实时块在上下文占用之前',
      side.indexOf('主代理') >= 0 && side.indexOf('主代理') < side.indexOf('上下文占用'), side.slice(0, 240));
    ok('侧栏有主/子 token 数额',
      /主\s*[\d.]+[kM]\s*\/\s*子\s*[\d.]+[kM]/.test(side), side.slice(0, 360));
    ok('状态条已渲染', !!barEl && bar.length > 0, bar.slice(0, 160));
    ok('侧栏显示会话平均 tok/s', /71\.2\s*tok\/s/.test(side), side.slice(0, 240));
    ok('标注为「会话平均」而非分轮', /会话平均/.test(side), side.slice(0, 240));
    ok('tok/s 紧随主代理行', (function(){
      var rows = Array.from(document.querySelectorAll('#wb-hud-side .hud-live-row'));
      var iMain = rows.findIndex(function(n){ return /主代理/.test(n.innerText); });
      var iTps = rows.findIndex(function(n){ return /tok\/s/.test(n.innerText); });
      return iMain >= 0 && iTps === iMain + 1;
    })(), side.slice(0, 260));
    ok('tok/s 有说明性 tooltip', (function(){
      var n = Array.from(document.querySelectorAll('#wb-hud-side .hud-live-row'))
        .find(function(x){ return /tok\/s/.test(x.innerText); });
      return n && /dsh/.test(n.title || '') && /挂机/.test(n.title || '');
    })(), side.slice(0, 260));
    // ---- 侧栏顺序：token 消耗上顶、上下文占用最底 ----
    var iMain = side.indexOf('主 1.00M'), iFee = side.indexOf('本会话'),
        iCtx = side.indexOf('上下文占用'), iSubSec = side.indexOf('子代理 · 2 个'),
        iCache = side.indexOf('缓存命中');
    ok('token 消耗在费用之前', iMain >= 0 && iFee >= 0 && iMain < iFee,
      'iMain=' + iMain + ' iFee=' + iFee);
    ok('上下文占用在最底（在子代理分区之后）', iCtx >= 0 && iSubSec >= 0 && iCtx > iSubSec,
      'iCtx=' + iCtx + ' iSubSec=' + iSubSec);
    ok('上下文占用在费用之后', iCtx > iFee, 'iCtx=' + iCtx + ' iFee=' + iFee);
    ok('杂项缓存命中不被带到最顶', iCache >= 0 && iCache > iMain,
      'iCache=' + iCache + ' iMain=' + iMain);
  } catch (e) {
    document.title = 'VERIFY ERROR :: ' + e.message;
    return;
  }
  var f = window.__VERIFY__.filter(function (r) { return !r.pass; });
  document.title = f.length
    ? ('VERIFY FAIL ' + f.length + '/' + window.__VERIFY__.length + ' :: ' + f.map(function (x) { return x.name; }).join(' | '))
    : ('VERIFY PASS ' + window.__VERIFY__.length + '/' + window.__VERIFY__.length);
})();
</script>
</body></html>"""


def _no_sub_variant(payload):
    """无子代理变体：给边界验证用。只改数据，不改断言代码。"""
    payload["tokens"]["sub"] = {"input": 0, "output": 0, "cacheRead": 0,
                                "cacheCreate": 0, "requests": 0}
    payload["tokens"]["main"] = {"input": 1001000, "output": 2000, "cacheRead": 900000,
                                 "cacheCreate": 0, "requests": 667}
    payload["tokens"]["input"] = 1001000
    payload["tokens"]["output"] = 2000
    payload["tokens"]["total"] = 1003000
    payload["subAgents"] = []
    payload["live"] = {"main": {"turn": 3, "steps": 2, "crid": "x", "at": 1796000000000},
                       "subs": []}
    return payload


def main():
    ui = os.path.join(PLUGIN, "ui")
    js = open(os.path.join(ui, "inject.js"), encoding="utf-8").read()
    css = open(os.path.join(ui, "inject.css"), encoding="utf-8").read()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    payload = PAYLOAD
    no_sub = bool(os.environ.get("WB_VERIFY_NOSUB"))
    no_speed = bool(os.environ.get("WB_VERIFY_NOSPEED"))
    if no_speed:
        PAYLOAD["speed"] = {"ttftMs": 3750,
                            "main": {"tps": None, "out": 50, "ms": 1000, "n": 1},
                            "sub": None}
    if no_sub:
        payload = _no_sub_variant(json.loads(json.dumps(PAYLOAD)))
    html = (HTML
            .replace("__PAYLOAD_JSON__", json.dumps(payload, ensure_ascii=False))
            .replace("__CSS_JSON__", json.dumps(css))
            .replace("__INJECT_JS__", js))
    target = OUT_NOSPEED if no_speed else (OUT_NOSUB if no_sub else OUT)
    with open(target, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(html)
    print("已生成 %s（%.1f KB）" % (target, os.path.getsize(target) / 1024))
    return 0


if __name__ == "__main__":
    sys.exit(main())
