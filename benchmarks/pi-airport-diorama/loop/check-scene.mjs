#!/usr/bin/env node
// Scene check for the acceptance criteria in .ai/project.md:
//
//   check 4  everything sits right: overlaps == 0, maxGroundGapM < 0.1 and
//            outsideIsland == 0 at t=0 and 6 more ops times across the loop,
//            for the default seed and two others (42, 987654)
//   check 5  framing: hero view islandOnScreen == 1 and bgMeanLum < 0.08,
//            the same at 8 orbitpos values (0, 0.125, ... 0.875)
//   check 7  operations run: with `paused` unset, two samples 3 s apart show
//            movingAircraft >= 3 and movingVehicles >= 10 with positions
//            changed and the radar antenna rotated; across one full ops loop
//            (0-600 s, paused seek) at least one landing touchdown and one
//            takeoff liftoff are observed
//
// Usage: node tools/check-scene.mjs [--wait 4000] [--move-ms 3000]
// Prints a table, then PASS/FAIL per check. Exit code 1 on any failure.
// Drives headless Chrome over CDP the same way tools/shot.mjs does.
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { join, extname, resolve, dirname } from "node:path";
import { tmpdir } from "node:os";
import { mkdtemp, rm } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(`--${k}`); return i >= 0 ? +args[i + 1] : d; };
const W = 1600, H = 900;
const WAIT = opt("wait", 4000);          // ms after load before sampling
const MOVE_MS = opt("move-ms", 3000);    // movement sampling window

const SEEDS = [1337, 42, 987654];
const TIMES = [0, 100, 200, 300, 400, 500, 590]; // t=0 plus 6 across the loop
const GAP_LIMIT = 0.1;
const ORBIT_POS = [0, 0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875];
const LOOP_S = 600, LOOP_STEP = 2;       // full ops loop sweep (s)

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
const profile = await mkdtemp(join(tmpdir(), "scene-chrome-"));
const chrome = spawn(process.env.CHROME || "google-chrome-stable", [
  "--headless=new", "--no-sandbox", "--no-first-run", "--hide-scrollbars", "--mute-audio",
  "--enable-gpu", "--ignore-gpu-blocklist", "--use-angle=vulkan", "--enable-unsafe-swiftshader",
  // CDP-created tabs can be throttled as background pages (rAF stalls); keep
  // timers/frames running at full rate.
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

/** Open a page, wait for __diag.ready + WAIT, run fn(sessionId), close the tab. */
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
    await send("Page.navigate", { url: `http://127.0.0.1:${port}/index.html?${query}` }, sessionId);
    const readyExpr = `new Promise(r=>{const t0=performance.now();(function w(){const d=window.__diag;if(d&&d.ready)return r(true);performance.now()-t0>20000?r(false):requestAnimationFrame(w)})()})`;
    const ready = (await send("Runtime.evaluate", { expression: readyExpr, awaitPromise: true, returnByValue: true }, sessionId)).result.value;
    if (!ready) throw new Error("page not ready within 20 s");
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
const diagOf = async sid => JSON.parse(await evalJs(sid, "JSON.stringify(window.__diag)"));

// --- check 4: overlaps / ground gap / outside island at three seeds x seven times
console.log(`check-scene: seeds ${SEEDS.join(", ")}, times ${TIMES.join(", ")}, wait ${WAIT} ms, move window ${MOVE_MS} ms\n`);
const sitRows = [];
for (const seed of SEEDS) {
  const q = `paused=1&ui=0&seed=${seed}&cam=orbit&orbitpos=0.25&t=0`;
  try {
    const { result, errors } = await withPage(q, sid => evalJs(sid, `(async () => {
      const out = [];
      for (const t of ${JSON.stringify(TIMES)}) {
        window.__three.setOpsTime(t);
        for (let i = 0; i < 5; i++) await new Promise(r => requestAnimationFrame(r));
        const d = window.__diag;
        out.push({ t, overlaps: d.overlaps, gap: d.maxGroundGapM, outside: d.outsideIsland });
      }
      return out;
    })()`));
    sitRows.push({ seed, rows: result, errors });
  } catch (e) {
    sitRows.push({ seed, error: e.message });
  }
}

// --- check 5: framing at hero + 8 orbit positions ------------------------------
let frame = null;
try {
  frame = await withPage("paused=1&ui=0&cam=orbit&orbitpos=0&t=40", sid => evalJs(sid, `(async () => {
    const settle = async () => { for (let i = 0; i < 45; i++) await new Promise(r => requestAnimationFrame(r)); };
    const read = () => ({ on: window.__diag.islandOnScreen, bg: window.__diag.bgMeanLum });
    const cam = window.__three.cameras;
    cam.name = "hero"; await settle();
    const hero = read();
    cam.name = "orbit";
    const orb = [];
    for (const f of ${JSON.stringify(ORBIT_POS)}) { cam.orbitpos = f; await settle(); orb.push({ f, ...read() }); }
    return { hero, orb };
  })()`));
} catch (e) { frame = { error: e.message }; }

// --- check 7a: motion with paused unset, two samples 3 s apart ------------------
let move = null;
try {
  move = await withPage("ui=0&cam=orbit&orbitpos=0.3&t=40", async sid => {
    const read = () => evalJs(sid, `JSON.stringify({
      ma: window.__diag.movingAircraft, ops: window.__diag.opsTime,
      mv: window.__diag.movingVehicles,
      traffic: window.__three.traffic.state.map(s => [s.id, s.x, s.z, s.visible ? 1 : 0]),
      movers: window.__three.vehicles.moverState.map(s => [s.x, s.z]),
      radar: window.__three.buildings.radarAntenna.rotation.y })`);
    const s0 = JSON.parse(await read());
    await sleep(MOVE_MS);
    const s1 = JSON.parse(await read());
    return { s0, s1 };
  });
} catch (e) { move = { error: e.message }; }

// --- check 7b: one full ops loop, paused seek: touchdown + liftoff --------------
let loop = null;
try {
  loop = await withPage("paused=1&ui=0&cam=top&t=0", sid => evalJs(sid, `(async () => {
    const rows = [];
    for (let t = 0; t <= ${LOOP_S}; t += ${LOOP_STEP}) {
      window.__three.setOpsTime(t);
      await new Promise(r => requestAnimationFrame(r));
      const st = window.__three.traffic.state;
      const land = st.find(s => s.id === "land"), to = st.find(s => s.id === "to");
      rows.push([t, land.phase, +land.y.toFixed(2), to.phase, +to.y.toFixed(2)]);
    }
    return rows;
  })()`));
} catch (e) { loop = { error: e.message }; }

// --- report --------------------------------------------------------------------
const pad = (s, n) => String(s).padEnd(n);
const padL = (s, n) => String(s).padStart(n);

console.log(`check 4  overlaps == 0, maxGroundGapM < ${GAP_LIMIT}, outsideIsland == 0 (paused seek, 7 times x 3 seeds)`);
console.log(pad("seed", 10) + TIMES.map(t => padL(`t${t}`, 8)).join("") + "   worst(gap/ovl/out)");
console.log("-".repeat(10 + 8 * TIMES.length + 22));
for (const r of sitRows) {
  if (r.error) { console.log(pad(r.seed, 10) + `ERROR: ${r.error}`); continue; }
  let worstGap = 0, worstOvl = 0, worstOut = 0;
  const cells = r.rows.map(x => {
    worstGap = Math.max(worstGap, x.gap); worstOvl = Math.max(worstOvl, x.overlaps); worstOut = Math.max(worstOut, x.outside);
    const bad = x.overlaps !== 0 || !(x.gap < GAP_LIMIT) || x.outside !== 0;
    return padL(bad ? `BAD o${x.overlaps} g${x.gap.toFixed(2)} x${x.outside}` : "ok", 8);
  });
  console.log(pad(r.seed, 10) + cells.join("") + `   ${worstGap.toFixed(3)} / ${worstOvl} / ${worstOut}`);
}
console.log();

console.log("check 5  islandOnScreen == 1 and bgMeanLum < 0.08 (hero + 8 orbit positions)");
if (frame && !frame.error) {
  const f = (x) => `${x.on === 1 ? "on1" : `ON${x.on}`} bg${x.bg}`;
  console.log(pad("hero", 10) + f(frame.result.hero));
  for (const x of frame.result.orb) console.log(pad("orbit " + x.f, 10) + f(x));
} else {
  console.log(pad("framing", 10) + "ERROR: " + (frame?.error ?? "unknown"));
}
console.log();

console.log(`check 7  motion with paused unset (samples ${MOVE_MS} ms apart)`);
let moveLine = null;
if (move && !move.error) {
  const { s0, s1 } = move.result;
  const movedTraffic = s0.traffic.some((a, i) => a[1] !== s1.traffic[i][1] || a[2] !== s1.traffic[i][2]);
  const movedVeh = s0.movers.some((a, i) => a[0] !== s1.movers[i][0] || a[1] !== s1.movers[i][1]);
  moveLine = { ma: s1.ma >= 3 && s0.ma >= 3, mv: s1.mv >= 10 && s0.mv >= 10, movedTraffic, movedVeh,
    radar: s1.radar !== s0.radar, s0, s1 };
  console.log(`  movingAircraft  ${s0.ma} -> ${s1.ma}   (${moveLine.ma ? "ok" : "FAIL"})`);
  console.log(`  aircraft pos    ${moveLine.movedTraffic ? "changed" : "STUCK"}`);
  console.log(`  movingVehicles  ${s0.mv} -> ${s1.mv}   (${moveLine.mv ? "ok" : "FAIL"})`);
  console.log(`  vehicle pos     ${moveLine.movedVeh ? "changed" : "STUCK"}`);
  console.log(`  radar rot       ${s0.radar.toFixed(3)} -> ${s1.radar.toFixed(3)}   (${moveLine.radar ? "rotated" : "STUCK"})`);
} else {
  console.log("  ERROR: " + (move?.error ?? "unknown"));
}
console.log();

console.log(`check 7  one full ops loop (t 0-${LOOP_S} s step ${LOOP_STEP}, paused seek): touchdown + liftoff`);
let tdT = null, loT = null;
if (loop && !loop.error) {
  const rows = loop.result;
  for (let i = 1; i < rows.length; i++) {
    if (tdT === null && rows[i][1] === "rollout" && (rows[i - 1][1] === "flare" || rows[i - 1][1] === "approach") && rows[i][2] <= 0.05)
      tdT = rows[i][0];
    // liftoff: first "climb" sample (the rotation happens inside the "roll"
    // phase; the first climb sample still has y == 0, so confirm the climb
    // gains height on the next sample)
    if (loT === null && rows[i][3] === "climb" && rows[i - 1][3] !== "climb"
      && rows[i + 1] && rows[i + 1][4] > rows[i][4])
      loT = rows[i][0];
  }
  console.log(`  touchdown at t=${tdT ?? "NOT OBSERVED"}   liftoff at t=${loT ?? "NOT OBSERVED"}`);
} else {
  console.log("  ERROR: " + (loop?.error ?? "unknown"));
}
console.log();

// --- verdict -------------------------------------------------------------------
const fails = [];
const pageErrors = sitRows.reduce((n, r) => n + (r.errors?.length ?? 0), 0)
  + (frame?.errors?.length ?? 0) + (move?.errors?.length ?? 0) + (loop?.errors?.length ?? 0);
if (pageErrors) fails.push(`page errors: ${pageErrors} console errors across all pages`);
// check 4
for (const r of sitRows) {
  if (r.error) { fails.push(`seed ${r.seed}: ${r.error}`); continue; }
  for (const x of r.rows) {
    if (x.overlaps !== 0) fails.push(`seed ${r.seed} t=${x.t}: overlaps ${x.overlaps} != 0`);
    if (!(x.gap < GAP_LIMIT)) fails.push(`seed ${r.seed} t=${x.t}: maxGroundGapM ${x.gap} >= ${GAP_LIMIT}`);
    if (x.outside !== 0) fails.push(`seed ${r.seed} t=${x.t}: outsideIsland ${x.outside} != 0`);
  }
}
// check 5
if (frame && !frame.error) {
  const all = [frame.result.hero, ...frame.result.orb];
  for (const x of all) {
    if (x.on !== 1) fails.push(`framing: islandOnScreen ${x.on} != 1 (orbitpos ${x.f ?? "hero"})`);
    if (!(x.bg < 0.08)) fails.push(`framing: bgMeanLum ${x.bg} >= 0.08 (orbitpos ${x.f ?? "hero"})`);
  }
} else fails.push(`framing check failed: ${frame?.error ?? "unknown"}`);
// check 7a
if (move && !move.error) {
  if (!moveLine.ma) fails.push(`movingAircraft ${moveLine.s0.ma}/${moveLine.s1.ma} < 3`);
  if (!moveLine.movedTraffic) fails.push("aircraft positions did not change over 3 s");
  if (!moveLine.mv) fails.push(`movingVehicles ${moveLine.s0.mv}/${moveLine.s1.mv} < 10`);
  if (!moveLine.movedVeh) fails.push("vehicle positions did not change over 3 s");
  if (!moveLine.radar) fails.push("radar antenna did not rotate over 3 s");
} else fails.push(`movement sample failed: ${move?.error ?? "unknown"}`);
// check 7b
if (loop && !loop.error) {
  if (tdT === null) fails.push("no landing touchdown observed across the ops loop");
  if (loT === null) fails.push("no takeoff liftoff observed across the ops loop");
} else fails.push(`ops loop sweep failed: ${loop?.error ?? "unknown"}`);

if (fails.length) {
  console.log(`FAIL (${fails.length})`);
  for (const f of fails) console.log("  - " + f);
} else {
  console.log("PASS: checks 4, 5 and 7 all satisfied");
}

ws.close(); chrome.kill(); server.close();
await rm(profile, { recursive: true, force: true }).catch(() => {});
process.exit(fails.length ? 1 : 0);