/* 主进程扫描逻辑的回归测试（直接用 ui/main_addon.js 里的真实代码，只切片不重写）。
 *
 * 背景（2026-11-28）：客户端把子代理的请求写在 <会话ID>/subagents/*.jsonl，
 * 主进程原先只扫 <会话ID>.jsonl，于是账本漏掉子代理的 token 与费用
 * （实测某会话主文件 7.98M、子代理 25.06M，界面只显示 8M、费用少算 78%）。
 *
 * 这里验证四件事：
 *   1) 子代理文件能被发现并计入同一会话
 *   2) 子代理部分单独记一份（h.sub），用于"其中子代理"展示
 *   3) 增量追加不会重复计数
 *   4) 文件被重写（截断）时整会话重建，数字不丢也不翻倍
 *
 * 用法：node scripts/test_hist_scan.js [main_addon.js 路径]
 */
const fs = require("fs");
const os = require("os");
const path = require("path");

const MAIN = process.argv[2] || path.join(__dirname, "..", "ui", "main_addon.js");
const src = fs.readFileSync(MAIN, "utf8");

const a = src.indexOf("    var SUBMAP = {");
const b = src.indexOf("    function findJsonl(sid) {");
if (a < 0 || b < 0 || b <= a) {
  console.error("[x] 切片失败：main_addon.js 里找不到扫描段（SUBMAP / findJsonl 边界）");
  process.exit(2);
}
const block = src.slice(a, b);

// 源码里这两个工具定义在切片之外，按其语义注入
function _fkey(p) { return String(p || "").replace(/\\/g, "/"); }
function _cached(u) {
  if (!u) return 0;
  let c = 0;
  if (u.inputTokensDetails && u.inputTokensDetails.length) {
    for (let i = 0; i < u.inputTokensDetails.length; i++) c += (u.inputTokensDetails[i].cached_tokens || 0);
  }
  if (!c) c = u.cache_read_input_tokens || u.cacheReadInputTokens || 0;
  return c;
}
function cridMs(id) {
  const ms = parseInt(String(id || "").slice(0, 12), 16);
  return (ms >= 1420070400000 && ms <= 4102444800000) ? ms : 0;
}

const HIST = {}, HSCAN = {}, FILES = {};
const fileMap = () => FILES;
const api = new Function("fs", "path", "fileMap", "HIST", "HSCAN", "_fkey", "_cached", "cridMs",
  block + "\nreturn { histOf: histOf, subFiles: subFiles, liveOf: liveOf, speedOf: speedOf };")(
  fs, path, fileMap, HIST, HSCAN, _fkey, _cached, cridMs);

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "wb-hist-"));
const SID = "aaaa1111-2222-3333-4444-555566667777";
const proj = path.join(tmp, "proj");
fs.mkdirSync(path.join(proj, SID, "subagents"), { recursive: true });
const mainFile = path.join(proj, SID + ".jsonl");
const subFile = path.join(proj, SID, "subagents", "agent-x.jsonl");

function row(crid, model, i, o, cr, agent, ts) {
  const pd = {
    conversationRequestId: crid, requestModelId: model,
    usage: { inputTokens: i, outputTokens: o, requests: 1,
             inputTokensDetails: [{ cached_tokens: cr }] } };
  if (agent) { pd.agent = agent; pd.isSubAgent = true; }
  return JSON.stringify({ timestamp: ts || Date.now(), providerData: pd }) + "\n";
}

// 子代理的工具调用行（type=function_call，名字在顶层 name）
function toolRow(name, agent, ts) {
  return JSON.stringify({ type: "function_call", name: name, callId: "c" + Math.random(),
    timestamp: ts || Date.now(),
    providerData: { agent: agent, isSubAgent: true } }) + "\n";
}

let fails = 0;
function ok(name, cond, detail) {
  console.log((cond ? "  [ok] " : "  [x] ") + name + (cond ? "" : "  " + (detail || "")));
  if (!cond) fails++;
}

try {
  fs.writeFileSync(mainFile, row("01a21d61ddda73c9b9e56f784b078fc5", "custom-local:deepseek-v4.1-flash-1017", 1000000, 1000, 0));
  fs.writeFileSync(subFile, row("01a21d6ab91b7a8783dbc6b9cb184700", "custom-local:deepseek-v4.1-flash-1017", 5000000, 5000, 0));
  FILES[SID] = mainFile;

  let h = api.histOf(SID, mainFile);
  ok("子代理文件被发现", api.subFiles(SID).length === 1, JSON.stringify(api.subFiles(SID)));
  ok("input 汇总含子代理（6,000,000）", h.input === 6000000, String(h.input));
  ok("sub.input 单列（5,000,000）", h.sub.input === 5000000, String(h.sub.input));
  ok("requests 计 2 次", h.requests === 2, String(h.requests));
  ok("reqModels 两个请求都在", Object.keys(h.reqModels).length === 2, JSON.stringify(Object.keys(h.reqModels)));
  ok("主线程最近请求被单独记录（单位判定用）", h.lastMainModel === "custom-local:deepseek-v4.1-flash-1017",
    String(h.lastMainModel));

  fs.appendFileSync(subFile, row("01a21d6ab91b7a8783dbc6b9cb184701", "custom-local:deepseek-v4.1-flash-1017", 100, 10, 0));
  h = api.histOf(SID, mainFile);
  ok("追加后不重复计数（input=6,000,100）", h.input === 6000100, String(h.input));

  fs.writeFileSync(subFile, row("01a21d6ab91b7a8783dbc6b9cb184700", "custom-local:deepseek-v4.1-flash-1017", 2000000, 2000, 0));
  h = api.histOf(SID, mainFile);
  ok("子代理文件被重写后整会话重建（3,000,000）", h.input === 3000000, String(h.input));
  ok("重建后 sub.input 正确（2,000,000）", h.sub.input === 2000000, String(h.sub.input));

  // ---- 子代理按 agent 分组（动态 / token / 时长） ----
  const SID2 = "bbbb1111-2222-3333-4444-555566667777";
  fs.mkdirSync(path.join(proj, SID2, "subagents"), { recursive: true });
  const main2 = path.join(proj, SID2 + ".jsonl");
  const aFile = path.join(proj, SID2, "subagents", "agent-a.jsonl");
  const bFile = path.join(proj, SID2, "subagents", "agent-b.jsonl");
  const t0 = Date.now() - 600000, t1 = Date.now() - 420000, t2 = Date.now() - 60000;
  fs.writeFileSync(main2, row("01a21d61ddda73c9b9e56f784b078fc5", "deepseek-v4.1-flash", 1000, 10, 0, "", t0));
  fs.writeFileSync(aFile,
    row("01a21d6ab91b7a8783dbc6b9cb184700", "custom-local:deepseek-v4.1-flash-1017", 1000000, 100, 0, "software-architect", t0)
    + toolRow("Bash", "software-architect", t0 + 1000)
    + toolRow("Bash", "software-architect", t0 + 2000)
    + toolRow("Read", "software-architect", t0 + 3000)
    + row("01a21d6ab91b7a8783dbc6b9cb184701", "custom-local:deepseek-v4.1-flash-1017", 2000000, 200, 0, "software-architect", t1));
  const a2File = path.join(proj, SID2, "subagents", "agent-a2.jsonl");
  fs.writeFileSync(a2File,
    row("01a21d6ab91b7a8783dbc6b9cb184900", "custom-local:deepseek-v4.1-flash-1017", 100, 10, 0, "software-architect", t2));
  fs.writeFileSync(bFile,
    row("01a21d6ab91b7a8783dbc6b9cb184800", "custom-local:deepseek-v4.1-flash-1017", 500000, 50, 0, "software-engineer", t1)
    + toolRow("Edit", "software-engineer", t2));
  FILES[SID2] = main2;

  const h2 = api.histOf(SID2, main2);
  const ag = h2.subAgents || {};
  ok("按 agent 分成 2 组", Object.keys(ag).length === 2, JSON.stringify(Object.keys(ag)));
  ok("architect 的 token 归组正确（3,000,100）", (ag["software-architect"] || {}).input === 3000100,
    JSON.stringify(ag["software-architect"]));
  ok("architect 有 2 个日志文件", (ag["software-architect"] || {}).files === 2,
    String((ag["software-architect"] || {}).files));
  ok("architect 记 3 个请求轮次", (ag["software-architect"] || {}).turns === 3,
    JSON.stringify(ag["software-architect"] && ag["software-architect"].turns));
  const tools = (ag["software-architect"] || {}).tools || {};
  ok("architect 的工具动态（Bash×2 / Read×1）", tools.Bash === 2 && tools.Read === 1, JSON.stringify(tools));
  ok("engineer 独立成组（500,000）", (ag["software-engineer"] || {}).input === 500000,
    JSON.stringify(ag["software-engineer"]));
  // 时长 = 各文件自身跨度之和；若按"全部请求首尾差"会算成 t2-t0（隔了很久），那是假的
  const archMs = (ag["software-architect"] || {}).ms || 0;
  ok("architect 时长 = 文件跨度之和（≈3 分钟，而非跨到 t2 的 9 分钟）",
    Math.abs(archMs - (t1 - t0)) < 5, archMs + " vs 首尾差 " + (t2 - t0));
  ok("会话合计仍正确（1,000 + 3,000,100 + 500,000）", h2.input === 3501100, String(h2.input));

  // ---- 实时吞吐 tok/s ----
  // 关键口径：固定开销按「请求次数」扣，不是按「轮次」扣。
  // 实测 763f286a 有一轮 76 次调用，只扣 1 次会把生成时间虚增 281 秒。
  const mkSpeedHist = (specs) => {
    const h = { reqUsage: {}, subCridAgent: {} };
    specs.forEach((x, idx) => {
      const reqs = x.reqs || 1;
      h.reqUsage["c" + idx] = {
        output: x.out, first: 1000, last: 1000 + x.ms, steps: reqs, requests: reqs, input: 100
      };
      if (x.sub) h.subCridAgent["c" + idx] = "agent-x";
    });
    return h;
  };
  // 2 次调用 × 500 tok，每次 5750ms → 生成 = 2*(5.75-3.75) = 4s → 1000/4 = 250
  const sp1 = api.speedOf(mkSpeedHist([{ out: 500, ms: 5750 }, { out: 500, ms: 5750 }]), 3750);
  ok("speed.main 存在", !!sp1.main, JSON.stringify(sp1));
  ok("扣固定开销后 tps = 250", sp1.main && Math.abs(sp1.main.tps - 250) < 0.6, JSON.stringify(sp1.main));

  // 一轮 4 次调用、共 2000 tok、跨度 4*5750ms → 必须按 4 次扣
  const sp1b = api.speedOf(mkSpeedHist([{ out: 2000, ms: 4 * 5750, reqs: 4 }]), 3750);
  ok("按请求次数扣固定开销（4 次调用 → 250 tps）",
    sp1b.main && Math.abs(sp1b.main.tps - 250) < 0.6,
    JSON.stringify(sp1b.main) + " ← 若只扣 1 次会得到 ~370");

  // 样本不足：仅 1 次调用 → 不出数
  const sp2 = api.speedOf(mkSpeedHist([{ out: 50, ms: 1000 }]), 3750);
  ok("样本不足（n<2）时不出数", sp2.main === null, JSON.stringify(sp2));

  // 生成时间为负 → tps 必须 null（不是负数/Infinity）
  const sp2b = api.speedOf(mkSpeedHist([{ out: 50, ms: 1000 }, { out: 50, ms: 1000 }]), 3750);
  ok("生成时间为负时 tps = null", sp2b.main && sp2b.main.tps === null, JSON.stringify(sp2b));

  // 主/子分开
  const sp3 = api.speedOf(mkSpeedHist([
    { out: 1000, ms: 5750 }, { out: 1000, ms: 5750 },
    { out: 200, ms: 3950, sub: true }, { out: 200, ms: 3950, sub: true }
  ]), 3750);
  ok("主线程与子代理分开统计",
    sp3.main && sp3.sub && sp3.main.out === 2000 && sp3.sub.out === 400, JSON.stringify(sp3));

  // 单次调用平均墙钟 >90s（含长空闲）→ 整轮剔除
  const sp4 = api.speedOf(mkSpeedHist([
    { out: 500, ms: 5750 }, { out: 500, ms: 5750 },
    { out: 999, ms: 300000 }
  ]), 3750);
  ok("含长空闲的轮次被剔除", sp4.main && sp4.main.out === 1000, JSON.stringify(sp4.main));

  // 脏数据：负数 / 字符串 / 缺时间戳 都不得污染结果
  const hDirty = { reqUsage: {
    a: { output: 500, first: 1000, last: 6750, requests: 1 },
    b: { output: 500, first: 1000, last: 6750, requests: 1 },
    c: { output: -100, first: 1000, last: 6750, requests: 1 },
    d: { output: "300", first: 1000, last: 6750, requests: 1 },
    e: { output: 400, first: 0, last: 6750, requests: 1 }
  }, subCridAgent: {} };
  const sp5 = api.speedOf(hDirty, 3750);
  // 只有 a、b 两条合法（各 500 tok）；c 负数、d 字符串、e 缺 first 全部应被拒
  ok("脏数据（负数/字符串/缺时间戳）不计入",
    sp5.main && sp5.main.out === 1000 && sp5.main.n === 2, JSON.stringify(sp5.main));

  // 非法 ttftMs：负数 / NaN 不得让速度失真
  const bad1 = api.speedOf(mkSpeedHist([{ out: 500, ms: 5750 }, { out: 500, ms: 5750 }]), -5000);
  ok("ttftMs 为负数时回退默认值", bad1.ttftMs === 3750, JSON.stringify(bad1.ttftMs));
  const bad2 = api.speedOf(mkSpeedHist([{ out: 500, ms: 5750 }, { out: 500, ms: 5750 }]), NaN);
  ok("ttftMs 为 NaN 时回退默认值", bad2.ttftMs === 3750, JSON.stringify(bad2.ttftMs));

  // ---- 上下文变短（重建）事件：压缩标记之外的第二类信号 ----
  // 背景：新版客户端压缩时不再写 cmp_ 标记（技术设计6 实测：0 标记，但 input 三次下跌
  // 414k→360k、450k→307k、346k→309k）。只看标记会让「压缩」永远显示 0。
  const SID3 = "cccc1111-2222-3333-4444-555566667777";
  fs.mkdirSync(path.join(proj, SID3, "subagents"), { recursive: true });
  const main3 = path.join(proj, SID3 + ".jsonl");
  const sub3 = path.join(proj, SID3, "subagents", "agent-c.jsonl");
  const T = Date.now() - 3600000;
  const ctx = (i, ts) => row("01a21d6ab91b7a8783dbc6b9cb2" + String(100 + i), "deepseek-v4.1-flash", i, 10, 0, "", ts);
  fs.writeFileSync(main3,
    ctx(100000, T)                    // 起点
    + ctx(200000, T + 60000)          // 涨
    + ctx(150000, T + 120000)         // 跌 25% → 第 1 次事件
    + ctx(100000, T + 180000)         // 6 分钟内继续跌 → 并入同一次（200k→100k = -50%）
    + ctx(300000, T + 1500000)        // 25 分钟后重新长起来
    + ctx(250000, T + 1560000));      // 跌 17% → 第 2 次事件
  // 子代理自己的上下文暴跌不算本会话的压缩
  fs.writeFileSync(sub3,
    row("01a21d6ab91b7a8783dbc6b9cb2f01", "custom-local:deepseek-v4.1-flash-1017", 500000, 10, 0, "writer", T)
    + row("01a21d6ab91b7a8783dbc6b9cb2f02", "custom-local:deepseek-v4.1-flash-1017", 100000, 10, 0, "writer", T + 60000));
  FILES[SID3] = main3;

  const h3 = api.histOf(SID3, main3);
  const drops = h3.ctxDrops || [];
  ok("识别出 2 次上下文变短（同一次的多段下跌合并）", drops.length === 2,
    JSON.stringify(drops.map(d => Math.round(d.pct))));
  ok("第 1 次幅度按整段算 = 50%", drops[0] && Math.abs(drops[0].pct - 50) < 0.5,
    drops[0] && String(drops[0].pct));
  ok("第 2 次幅度 = 17%", drops[1] && Math.abs(drops[1].pct - 16.7) < 0.6,
    drops[1] && String(drops[1].pct));
  ok("子代理的上下文暴跌不计入本会话", drops.length === 2, String(drops.length));
} finally {
  fs.rmSync(tmp, { recursive: true, force: true });
}

console.log(fails ? "\nFAIL " + fails : "\nPASS 全部通过");
process.exit(fails ? 1 : 0);
