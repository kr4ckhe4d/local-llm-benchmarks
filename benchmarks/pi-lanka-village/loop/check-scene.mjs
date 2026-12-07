#!/usr/bin/env node
// Scene check for the acceptance criteria in .ai/project.md:
//
//   check 4  everything sits right: maxGroundGapM < 0.15 and inWaterCount == 0
//            at the default seed and two others (1337, 42, 987654)
//   check 5  dagobaOnScreen true in the bund, temple, drone and walk views,
//            and at >= 6 of the 10 walk positions (walkpos 0, 0.1, ... 0.9)
//   check 7  motion works: with `paused` unset, two samples 3 s apart show the
//            walk advancing, the egrets moving and the water animating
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
const GAP_LIMIT = 0.15;
const WALK_ON_MIN = 6;                   // dagobaOnScreen at >= this many of 10 positions
const WALK_POS = Array.from({ length: 10 }, (_, i) => +(i / 10).toFixed(1));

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

// --- check 4: ground gaps and water at three seeds ----------------------------
console.log(`check-scene: seeds ${SEEDS.join(", ")}, wait ${WAIT} ms, move window ${MOVE_MS} ms\n`);
const gapRows = [];
for (const seed of SEEDS) {
  const q = `paused=1&ui=0&seed=${seed}&cam=bund&time=10`;
  try {
    const r = await withPage(q, diagOf);
    gapRows.push({ seed, ...r, gap: r.result.maxGroundGapM, inWater: r.result.inWaterCount });
  } catch (e) {
    gapRows.push({ seed, error: e.message });
  }
}

// --- check 5: dagoba on screen in the four review cams -------------------------
const camViews = [["bund", "cam=bund&time=10"], ["temple", "cam=temple&time=15"],
  ["drone", "cam=drone&time=12"], ["walk", "cam=walk"]];
const camRows = [];
for (const [label, q] of camViews) {
  try {
    const r = await withPage(`paused=1&ui=0&${q}`, diagOf);
    camRows.push({ label, ...r, onScreen: !!r.result.dagobaOnScreen });
  } catch (e) {
    camRows.push({ label, error: e.message });
  }
}
// walk sweep: one page, walkT set per position (paused keeps everything else fixed)
let walkSweep = null;
try {
  walkSweep = await withPage("paused=1&ui=0&cam=walk&time=16", async sid => {
    const rows = [];
    for (const f of WALK_POS) {
      await evalJs(sid,
        `window.__three.cameras.walkT = ${f}; new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))`);
      const d = await diagOf(sid);
      rows.push({ f, onScreen: !!d.dagobaOnScreen });
    }
    return rows;
  });
} catch (e) { walkSweep = { error: e.message }; }

// --- check 7: motion with paused unset ------------------------------------------
let move = null;
try {
  move = await withPage("ui=0&cam=walk&time=10", async sid => {
    const read = () => evalJs(sid,
      `JSON.stringify({walkPos:window.__diag.walkPos,` +
      `egret:window.__three.life.egretMesh.instanceMatrix.array[12],` +
      `water:window.__three.tank.water.material.uniforms.time.value})`);
    const s0 = JSON.parse(await read());
    await sleep(MOVE_MS);
    const s1 = JSON.parse(await read());
    return { s0, s1 };
  });
} catch (e) { move = { error: e.message }; }

// --- report --------------------------------------------------------------------
const pad = (s, n) => String(s).padEnd(n);
const padL = (s, n) => String(s).padStart(n);
const rowErr = r => r.error ? `ERROR: ${r.error}` : null;

console.log("check 4  maxGroundGapM < " + GAP_LIMIT + ", inWaterCount == 0 (cam=bund&time=10)");
console.log(pad("seed", 10) + pad("gapM", 9) + "inWater");
console.log("-".repeat(26));
for (const r of gapRows) {
  const e = rowErr(r);
  if (e) { console.log(pad(r.seed, 10) + e); continue; }
  console.log(pad(r.seed, 10) + padL(r.gap.toFixed(3), 9) + padL(r.inWater, 8));
}
console.log();

console.log("check 5  dagobaOnScreen (paused=1)");
for (const r of camRows) {
  const e = rowErr(r);
  console.log(pad(r.label, 8) + (e ?? (r.onScreen ? "true " : "FALSE")) + (r.errors?.length ? `  (${r.errors.length} page errors)` : ""));
}
if (walkSweep && !walkSweep.error) {
  console.log(pad("walk sweep", 8) + walkSweep.result.map(r => `${r.f}:${r.onScreen ? "1" : "0"}`).join(" "));
} else {
  console.log(pad("walk sweep", 8) + "ERROR: " + (walkSweep?.error ?? "unknown"));
}
console.log();

console.log("check 7  motion with paused unset (3 s apart)");
let moveLine = null;
if (move && !move.error) {
  const { s0, s1 } = move.result;
  moveLine = { walk: s1.walkPos !== s0.walkPos, egret: s1.egret !== s0.egret, water: s1.water > s0.water, s0, s1 };
  console.log(`  walkPos  ${s0.walkPos} -> ${s1.walkPos}   (${moveLine.walk ? "moved" : "STUCK"})`);
  console.log(`  egret x  ${s0.egret.toFixed(3)} -> ${s1.egret.toFixed(3)}   (${moveLine.egret ? "moved" : "STUCK"})`);
  console.log(`  water t  ${s0.water.toFixed(2)} -> ${s1.water.toFixed(2)}   (${moveLine.water ? "animated" : "STUCK"})`);
} else {
  console.log("  ERROR: " + (move?.error ?? "unknown"));
}
console.log();

const fails = [];
const pageErrors = [...gapRows, ...camRows].reduce((n, r) => n + (r.errors?.length ?? 0), 0)
  + (walkSweep?.errors?.length ?? 0) + (move?.errors?.length ?? 0);
if (pageErrors) fails.push(`page errors: ${pageErrors} console errors across all pages`);
// check 4
for (const r of gapRows) {
  if (r.error) { fails.push(`seed ${r.seed}: ${r.error}`); continue; }
  if (!(r.gap < GAP_LIMIT)) fails.push(`seed ${r.seed}: maxGroundGapM ${r.gap} >= ${GAP_LIMIT}`);
  if (r.inWater !== 0) fails.push(`seed ${r.seed}: inWaterCount ${r.inWater} != 0`);
}
// check 5
for (const r of camRows) {
  if (r.error) { fails.push(`cam ${r.label}: ${r.error}`); continue; }
  if (!r.onScreen) fails.push(`cam ${r.label}: dagobaOnScreen false`);
}
if (walkSweep && !walkSweep.error) {
  const on = walkSweep.result.filter(r => r.onScreen).length;
  if (!(on >= WALK_ON_MIN)) fails.push(`dagobaOnScreen at ${on}/10 walk positions (< ${WALK_ON_MIN})`);
} else fails.push(`walk sweep failed: ${walkSweep?.error ?? "unknown"}`);
// check 7
if (move && !move.error) {
  if (!moveLine.walk) fails.push("walkPos did not advance over 3 s");
  if (!moveLine.egret) fails.push("egrets did not move over 3 s");
  if (!moveLine.water) fails.push("water time uniform did not advance over 3 s");
} else fails.push(`movement sample failed: ${move?.error ?? "unknown"}`);

if (fails.length) {
  console.log(`FAIL (${fails.length})`);
  for (const f of fails) console.log("  - " + f);
} else {
  console.log("PASS: checks 4, 5 and 7 all satisfied");
}

ws.close(); chrome.kill(); server.close();
await rm(profile, { recursive: true, force: true }).catch(() => {});
process.exit(fails.length ? 1 : 0);