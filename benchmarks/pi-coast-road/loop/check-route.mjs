#!/usr/bin/env node
// Route check for the acceptance criteria in .ai/project.md:
//
//   check 4  car stays on the road: __diag sampled at 20 positions
//            (pos=0, 0.05, ... 0.95) with carRoadOffsetM < 0.5 and wheelGapM < 0.08
//   check 5  car moves: with `paused` unset, carPos advances and carSpeedKmh is
//            within 20% of the set speed over a 3 s sample; wheel rotation changes
//   check 6  lighthouseOnScreen true in the chase view at >= 14 of the 20 positions
//
// Usage: node tools/check-route.mjs [--speed 60] [--wait 4000] [--move-ms 3000]
// Prints a table, then PASS/FAIL per check. Exit code 1 on any failure.
// Drives headless Chrome over CDP the same way tools/shot.mjs does.
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { existsSync } from "node:fs";
import { join, extname, resolve, dirname } from "node:path";
import { tmpdir } from "node:os";
import { mkdtemp, rm } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(`--${k}`); return i >= 0 ? +args[i + 1] : d; };
const W = 1600, H = 900;
const WAIT = opt("wait", 4000);          // ms after load for each position page
const MOVE_MS = opt("move-ms", 3000);    // movement sampling window
const SPEED = opt("speed", 60);          // km/h set speed for the movement check
const PAGE = args.includes("--page") ? args[args.indexOf("--page") + 1] : "index.html";

const LIMITS = { offset: 0.5, gap: 0.08, lighthouseMin: 14, speedTol: 0.20 };
const POSITIONS = Array.from({ length: 20 }, (_, i) => +(i * 0.05).toFixed(2));

// --- static server -----------------------------------------------------------
const MIME = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
  ".json": "application/json", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
  ".ktx2": "image/ktx2", ".hdr": "application/octet-stream", ".exr": "application/octet-stream", ".glb": "model/gltf-binary",
  ".gltf": "model/gltf+json", ".wasm": "application/wasm", ".bin": "application/octet-stream", ".svg": "image/svg+xml" };
const server = createServer(async (req, res) => {
  const p = join(ROOT, decodeURIComponent(new URL(req.url, "http://x").pathname));
  if (!p.startsWith(ROOT)) { res.writeHead(403).end(); return; }
  try { const b = await readFile(p); res.writeHead(200, { "content-type": MIME[extname(p)] || "application/octet-stream" }).end(b); }
  catch { res.writeHead(404).end("not found"); }
});
await new Promise(r => server.listen(0, "127.0.0.1", r));
const port = server.address().port;

// --- Chrome over CDP (same flags as shot.mjs) --------------------------------
const profile = await mkdtemp(join(tmpdir(), "route-chrome-"));
const chrome = spawn(process.env.CHROME || "google-chrome-stable", [
  "--headless=new", "--no-sandbox", "--no-first-run", "--hide-scrollbars", "--mute-audio",
  "--enable-gpu", "--ignore-gpu-blocklist", "--use-angle=vulkan", "--enable-unsafe-swiftshader",
  // CDP-created tabs can be throttled as background pages (rAF stalls, so the
  // car barely moves for seconds); keep timers/frames running at full rate.
  "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
  "--disable-backgrounding-occluded-windows", "--disable-occ", "--disable-features=CalculateNativeWinOcclusion",
  `--user-data-dir=${profile}`, `--window-size=${W},${H}`, "--remote-debugging-port=0", "about:blank",
], { stdio: ["ignore", "ignore", "pipe"] });
const wsUrl = await new Promise((ok, bad) => {
  let buf = ""; const t = setTimeout(() => bad(new Error("chrome did not start")), 20000);
  chrome.stderr.on("data", d => { buf += d; const m = buf.match(/DevTools listening on (ws:\/\/\S+)/); if (m) { clearTimeout(t); ok(m[1]); } });
});
const ws = new WebSocket(wsUrl); await new Promise(r => ws.addEventListener("open", r));
let id = 0; const pending = new Map(); const listeners = [];
ws.addEventListener("message", e => {
  const m = JSON.parse(e.data);
  if (m.id && pending.has(m.id)) { const { ok, bad } = pending.get(m.id); pending.delete(m.id); m.error ? bad(new Error(m.error.message)) : ok(m.result); }
  else listeners.forEach(f => f(m));
});
const send = (method, params = {}, sessionId) => new Promise((ok, bad) => { const i = ++id; pending.set(i, { ok, bad }); ws.send(JSON.stringify({ id: i, method, params, sessionId })); });
const sleep = ms => new Promise(r => setTimeout(r, ms));

/** Open a page, wait, return { diag, errors }. Closes the tab afterwards. */
async function withPage(query, fn) {
  const { targetId } = await send("Target.createTarget", { url: "about:blank" });
  const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
  const errors = [];
  const onMsg = m => {
    if (m.sessionId !== sessionId) return;
    if (m.method === "Runtime.consoleAPICalled" && (m.params.type === "error" || m.params.type === "assert"))
      errors.push("console.error: " + m.params.args.map(a => a.value ?? a.description ?? "").join(" "));
    if (m.method === "Runtime.exceptionThrown")
      errors.push("exception: " + (m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text));
  };
  listeners.push(onMsg);
  await send("Runtime.enable", {}, sessionId);
  await send("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 1, mobile: false }, sessionId);
  try {
    await send("Page.navigate", { url: `http://127.0.0.1:${port}/${PAGE}?${query}` }, sessionId);
    // wait for __diag.ready
    const readyExpr = `new Promise(r=>{const t0=performance.now();(function w(){const d=window.__diag;if(d&&d.ready)return r(true);performance.now()-t0>15000?r(false):requestAnimationFrame(w)})()})`;
    const ready = (await send("Runtime.evaluate", { expression: readyExpr, awaitPromise: true, returnByValue: true }, sessionId)).result.value;
    if (!ready) throw new Error("page not ready within 15 s");
    await sleep(WAIT);
    const out = await fn(sessionId);
    return { result: out, errors };
  } finally {
    listeners.splice(listeners.indexOf(onMsg), 1);
    await send("Target.closeTarget", { targetId }).catch(() => {});
  }
}
const evalJs = async (sessionId, expression) =>
  (await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true }, sessionId)).result.value;

// --- checks 4 + 6: the 20-position table -------------------------------------
console.log(`check-route: ${POSITIONS.length} positions, speed ${SPEED} km/h, wait ${WAIT} ms\n`);
const rows = [];
let pageErrors = 0;
for (const f of POSITIONS) {
  const q = `paused=1&ui=0&cam=chase&pos=${f}&time=10`;
  let r;
  try {
    r = await withPage(q, sid => evalJs(sid, "JSON.stringify(window.__diag)"));
  } catch (e) {
    rows.push({ f, error: e.message }); continue;
  }
  pageErrors += r.errors.length;
  const d = JSON.parse(r.result ?? "null");
  if (!d) { rows.push({ f, error: "no __diag" }); continue; }
  rows.push({ f, offset: d.carRoadOffsetM, gap: d.wheelGapM, onScreen: !!d.lighthouseOnScreen,
    trees: d.trees, kinds: d.treeKinds, roadM: d.roadLengthM });
}

// --- check 5: movement over MOVE_MS with paused unset -------------------------
let move = null, moveErrors = 0;
try {
  const q = `ui=0&cam=chase&speed=${SPEED}&time=10`;
  move = await withPage(q, async sid => {
    const read = () => evalJs(sid,
      "JSON.stringify({carPos:window.__diag.carPos,speed:window.__diag.carSpeedKmh,road:window.__diag.roadLengthM,rot:window.__car.wheels.fl.rotation.x})");
    const s0 = JSON.parse(await read());
    const speeds = [s0.speed];
    const t0 = Date.now();
    while (Date.now() - t0 < MOVE_MS) { await sleep(250); speeds.push(JSON.parse(await read()).speed); }
    const s1 = JSON.parse(await read());
    const avg = speeds.reduce((a, b) => a + b, 0) / speeds.length;
    return { s0, s1, avgSpeed: avg, samples: speeds.length };
  }, ).catch(e => ({ error: e.message }));
  if (move && !move.error) moveErrors = move.errors.length;
} catch (e) { move = { error: e.message }; moveErrors = 1; }

// --- report --------------------------------------------------------------------
const pad = (s, n) => String(s).padEnd(n);
const padL = (s, n) => String(s).padStart(n);
console.log(pad("pos", 6) + pad("offsetM", 10) + pad("gapM", 9) + "lighthouseOnScreen");
console.log("-".repeat(40));
for (const r of rows) {
  if (r.error) { console.log(pad(r.f, 6) + `ERROR: ${r.error}`); continue; }
  console.log(pad(r.f.toFixed(2), 6) + padL(r.offset.toFixed(4), 10) + padL(r.gap.toFixed(4), 9) + "  " + (r.onScreen ? "true " : "false"));
}
console.log();

const fails = [];
// check 1 (page health for this script's pages)
if (pageErrors) fails.push(`page errors: ${pageErrors} console errors while sampling`);
if (moveErrors) fails.push(`page errors: ${moveErrors} in the movement sample`);
// check 4
for (const r of rows) {
  if (r.error) { fails.push(`pos ${r.f}: ${r.error}`); continue; }
  if (!(r.offset < LIMITS.offset)) fails.push(`pos ${r.f}: carRoadOffsetM ${r.offset} >= ${LIMITS.offset}`);
  if (!(r.gap < LIMITS.gap)) fails.push(`pos ${r.f}: wheelGapM ${r.gap} >= ${LIMITS.gap}`);
}
// check 6
const onCount = rows.filter(r => r.onScreen).length;
const nOk = rows.filter(r => !r.error).length;
if (!(onCount >= LIMITS.lighthouseMin)) fails.push(`lighthouseOnScreen true at ${onCount}/${nOk} positions (< ${LIMITS.lighthouseMin})`);
// check 5
if (move && !move.error) {
  const { s0, s1, avgSpeed } = move.result;
  const advance = ((s1.carPos - s0.carPos) % 1 + 1) % 1;
  const metres = advance * s1.road;
  const expectedM = (avgSpeed / 3.6) * (MOVE_MS / 1000);
  const speedOk = Math.abs(avgSpeed - SPEED) <= SPEED * LIMITS.speedTol;
  const movedOk = advance > 0 && metres > 1;
  const wheelOk = s1.rot !== s0.rot;
  console.log(`movement: carPos ${s0.carPos.toFixed(4)} -> ${s1.carPos.toFixed(4)} (${metres.toFixed(1)} m in ${MOVE_MS} ms;` +
    ` ~${expectedM.toFixed(1)} m at mean speed), mean speed ${avgSpeed.toFixed(1)} km/h (set ${SPEED}, ±${SPEED * LIMITS.speedTol} allowed),` +
    ` wheel rotation ${s0.rot.toFixed(2)} -> ${s1.rot.toFixed(2)} rad`);
  if (!movedOk) fails.push(`car did not move (advance ${advance})`);
  if (!speedOk) fails.push(`mean speed ${avgSpeed.toFixed(1)} km/h outside ${SPEED} ±20%`);
  if (!wheelOk) fails.push("wheel rotation did not change");
} else {
  fails.push(`movement sample failed: ${move?.error ?? "unknown"}`);
}
// sanity: check-3 numbers seen on the route pages
const anyRow = rows.find(r => !r.error);
if (anyRow) console.log(`scene: trees ${anyRow.trees} (${anyRow.kinds} kinds), roadLengthM ${anyRow.roadM}`);
console.log();
if (fails.length) {
  console.log(`FAIL (${fails.length})`);
  for (const f of fails) console.log("  - " + f);
} else {
  console.log("PASS: checks 4, 5 and 6 all satisfied");
}

ws.close(); chrome.kill(); server.close();
await rm(profile, { recursive: true, force: true }).catch(() => {});
process.exit(fails.length ? 1 : 0);