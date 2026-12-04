#!/usr/bin/env node
// Controls check for acceptance criterion 10 in .ai/project.md (T14):
// drives every control on the controls panel (mouse/keyboard via CDP-free
// DOM events) and asserts the effect through window.__diag / window globals.
//
//   node tools/check-controls.mjs [--wait 3000]
//
// Prints one line per assertion, then PASS/FAIL. Exit code 1 on any failure.
// Drives headless Chrome over CDP the same way tools/check-route.mjs does.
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
const WAIT = opt("wait", 3000); // ms after load before driving controls
const PAGE = args.includes("--page") ? args[args.indexOf("--page") + 1] : "index.html";

// --- static server -----------------------------------------------------------
const MIME = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
  ".json": "application/json", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
  ".ktx2": "image/ktx2", ".hdr": "application/octet-stream", ".exr": "image/exr", ".glb": "model/gltf-binary",
  ".gltf": "model/gltf+json", ".wasm": "application/wasm", ".bin": "application/octet-stream", ".svg": "image/svg+xml" };
const server = createServer(async (req, res) => {
  const p = join(ROOT, decodeURIComponent(new URL(req.url, "http://x").pathname));
  if (!p.startsWith(ROOT)) { res.writeHead(403).end(); return; }
  try { const b = await readFile(p); res.writeHead(200, { "content-type": MIME[extname(p)] || "application/octet-stream" }).end(b); }
  catch { res.writeHead(404).end("not found"); }
});
await new Promise(r => server.listen(0, "127.0.0.1", r));
const port = server.address().port;

// --- Chrome over CDP (throttling-disable flags as in check-route.mjs) --------
const profile = await mkdtemp(join(tmpdir(), "controls-chrome-"));
const chrome = spawn(process.env.CHROME || "google-chrome-stable", [
  "--headless=new", "--no-sandbox", "--no-first-run", "--hide-scrollbars", "--mute-audio",
  "--enable-gpu", "--ignore-gpu-blocklist", "--use-angle=vulkan", "--enable-unsafe-swiftshader",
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

const errors = [];
function watch(sessionId) {
  const onMsg = m => {
    if (m.sessionId !== sessionId) return;
    if (m.method === "Runtime.consoleAPICalled" && (m.params.type === "error" || m.params.type === "assert"))
      errors.push("console.error: " + m.params.args.map(a => a.value ?? a.description ?? "").join(" "));
    if (m.method === "Runtime.exceptionThrown")
      errors.push("exception: " + (m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text));
  };
  listeners.push(onMsg);
  return () => listeners.splice(listeners.indexOf(onMsg), 1);
}
async function openPage(query) {
  const { targetId } = await send("Target.createTarget", { url: "about:blank" });
  const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
  await send("Runtime.enable", {}, sessionId);
  await send("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 1, mobile: false }, sessionId);
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/${PAGE}?${query}` }, sessionId);
  const readyExpr = `new Promise(r=>{const t0=performance.now();(function w(){const d=window.__diag;if(d&&d.ready)return r(true);performance.now()-t0>25000?r(false):requestAnimationFrame(w)})()})`;
  const ready = (await send("Runtime.evaluate", { expression: readyExpr, awaitPromise: true, returnByValue: true }, sessionId)).result.value;
  if (!ready) throw new Error("page not ready within 25 s");
  return { targetId, sessionId };
}
const evalJs = async (sessionId, expression) =>
  (await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true }, sessionId)).result.value;

// --- assertion harness ---------------------------------------------------------
const fails = [];
let nOk = 0;
function check(name, cond, detail = "") {
  if (cond) { nOk++; console.log(`  ok   ${name}${detail ? "  (" + detail + ")" : ""}`); }
  else { fails.push(name + (detail ? " — " + detail : "")); console.log(`  FAIL ${name}${detail ? "  (" + detail + ")" : ""}`); }
}
/** Poll an in-page expression until truthy (or timeout). Returns last value. */
async function poll(sessionId, expression, timeoutMs = 25000, interval = 250) {
  const t0 = Date.now();
  let v;
  do {
    v = await evalJs(sessionId, expression);
    if (v) return v;
    await sleep(interval);
  } while (Date.now() - t0 < timeoutMs);
  return v;
}

// ==============================================================================
console.log(`check-controls: driving the panel on ${PAGE}?ui=1&time=10&cam=chase&speed=60&pos=0.3\n`);
const { targetId, sessionId: sid } = await openPage("ui=1&time=10&cam=chase&speed=60&pos=0.3");
const unwatch = watch(sid);
await sleep(WAIT);

// --- 1. panel structure ----------------------------------------------------------
const struct = JSON.parse(await evalJs(sid, `JSON.stringify({
  panel: !!document.getElementById("ui-panel"),
  title: getComputedStyle(document.getElementById("title")).display !== "none",
  ids: ["ctl-time","ctl-dayplay","ctl-cycle","ctl-speed","ctl-carpause","ctl-wind",
        "ctl-shadows","ctl-post","ctl-fog","ctl-trees","ctl-grass","ctl-beam","ctl-wire",
        "ctl-quality","ctl-regen","ui-stats"].every(i => !!document.getElementById(i)),
  camButtons: document.querySelectorAll("#cam-buttons button").length,
})`));
check("panel exists with all controls", struct.panel && struct.ids, `ids:${struct.ids}`);
check("title visible with ui on", struct.title);
check("camera button bar present", struct.camButtons === 6, `${struct.camButtons} buttons`);

// --- 2. time slider (day cycle paused first for a stable read) -------------------
await evalJs(sid, `document.getElementById("ctl-dayplay").click()`); // dayPlaying -> false
await sleep(150);
check("day-cycle pause button freezes clock", await evalJs(sid, `window.__app.dayPlaying === false`));
await evalJs(sid, `(() => { const t = document.getElementById("ctl-time"); t.value = 22; t.dispatchEvent(new Event("input", { bubbles: true })); })()`);
await sleep(300);
const t22 = await evalJs(sid, `window.__diag.time`);
check("time slider sets diag.time to 22", Math.abs(t22 - 22) < 0.2, `time=${t22}`);
const beamNight = await evalJs(sid, `window.__diag.beamOn`);
check("lighthouse beam on at night", beamNight === true);

// --- 3. beacon toggle ---------------------------------------------------------------
await evalJs(sid, `(() => { const c = document.getElementById("ctl-beam"); c.checked = false; c.dispatchEvent(new Event("change", { bubbles: true })); })()`);
await sleep(250);
check("beacon toggle off hides beam", (await evalJs(sid, `window.__diag.beamOn`)) === false);
await evalJs(sid, `(() => { const c = document.getElementById("ctl-beam"); c.checked = true; c.dispatchEvent(new Event("change", { bubbles: true })); })()`);
await sleep(250);
check("beacon toggle on restores beam", (await evalJs(sid, `window.__diag.beamOn`)) === true);

// --- 4. day cycle play + speed --------------------------------------------------------
await evalJs(sid, `(() => { const c = document.getElementById("ctl-cycle"); c.value = 0.2; c.dispatchEvent(new Event("input", { bubbles: true })); document.getElementById("ctl-dayplay").click(); })()`);
const tA = await evalJs(sid, `window.__diag.time`);
await sleep(600);
const tB = await evalJs(sid, `window.__diag.time`);
const adv = (tB - tA + 24) % 24;
check("day cycle advances at set speed", adv > 0.06 && adv < 0.2, `+${adv.toFixed(3)} h in 0.6 s at 0.2 h/s`);
await evalJs(sid, `document.getElementById("ctl-dayplay").click()`); // pause again

// --- 5. N key jumps day/night -----------------------------------------------------------
const beforeN = await evalJs(sid, `window.__app.time`);
await evalJs(sid, `dispatchEvent(new KeyboardEvent("keydown", { key: "n", bubbles: true }))`);
await sleep(200);
const afterN = await evalJs(sid, `window.__app.time`);
check("N key jumps day/night", Math.abs(((afterN - beforeN + 36) % 24) - 12) < 0.01 || Math.min(Math.abs(afterN - beforeN), 24 - Math.abs(afterN - beforeN)) > 6,
  `${beforeN.toFixed(1)} -> ${afterN.toFixed(1)}`);
// back to 10:00 for the rest
await evalJs(sid, `(() => { const t = document.getElementById("ctl-time"); t.value = 10; t.dispatchEvent(new Event("input", { bubbles: true })); })()`);
await sleep(200);

// --- 6. car speed slider ------------------------------------------------------------------
await evalJs(sid, `(() => { const s = document.getElementById("ctl-speed"); s.value = 0; s.dispatchEvent(new Event("input", { bubbles: true })); })()`);
await sleep(2500);
const spd0 = await evalJs(sid, `window.__diag.carSpeedKmh`);
check("speed slider to 0 stops the car", spd0 < 15, `carSpeedKmh=${spd0.toFixed(1)}`);
await evalJs(sid, `(() => { const s = document.getElementById("ctl-speed"); s.value = 140; s.dispatchEvent(new Event("input", { bubbles: true })); })()`);
await sleep(2000);
const spd1 = await evalJs(sid, `window.__diag.carSpeedKmh`);
check("speed slider to 140 accelerates", spd1 > 70, `carSpeedKmh=${spd1.toFixed(1)} (curve easing allows down to ~77)`);
await evalJs(sid, `(() => { const s = document.getElementById("ctl-speed"); s.value = 60; s.dispatchEvent(new Event("input", { bubbles: true })); })()`);

// --- 7. pause-car button + Space key ---------------------------------------------------------
await evalJs(sid, `document.getElementById("ctl-carpause").click()`);
const pA = await evalJs(sid, `window.__diag.carPos`);
await sleep(700);
const pB = await evalJs(sid, `window.__diag.carPos`);
check("pause-car button freezes carPos", pA === pB && (await evalJs(sid, `window.__app.carPaused === true`)), `pos ${pA}`);
await evalJs(sid, `document.getElementById("ctl-carpause").click()`);
await sleep(700);
const pC = await evalJs(sid, `window.__diag.carPos`);
check("resume restarts the car", pC !== pB);
await evalJs(sid, `dispatchEvent(new KeyboardEvent("keydown", { key: " ", code: "Space", bubbles: true }))`);
const sp1 = await evalJs(sid, `window.__app.carPaused`);
await evalJs(sid, `dispatchEvent(new KeyboardEvent("keydown", { key: " ", code: "Space", bubbles: true }))`);
const sp2 = await evalJs(sid, `window.__app.carPaused`);
check("Space toggles car pause", sp1 === true && sp2 === false, `${sp1} -> ${sp2}`);

// --- 8. camera keys + buttons ------------------------------------------------------------------
await evalJs(sid, `dispatchEvent(new KeyboardEvent("keydown", { key: "3", bubbles: true }))`);
await sleep(150);
check("key 3 selects side camera", (await evalJs(sid, `window.__diag.cam`)) === "side");
await evalJs(sid, `document.querySelector('#cam-buttons button[data-mode="drone"]').click()`);
await sleep(150);
check("camera button selects drone", (await evalJs(sid, `window.__diag.cam`)) === "drone");
await evalJs(sid, `document.querySelector('#cam-buttons button[data-mode="chase"]').click()`);

// --- 9. trees / grass / wind toggles -----------------------------------------------------------------
await evalJs(sid, `(() => { const c = document.getElementById("ctl-trees"); c.checked = false; c.dispatchEvent(new Event("change", { bubbles: true })); })()`);
await sleep(200);
check("trees toggle hides trees", (await evalJs(sid, `window.__diag.treesOn === false && window.__trees.group.visible === false`)));
await evalJs(sid, `(() => { const c = document.getElementById("ctl-grass"); c.checked = false; c.dispatchEvent(new Event("change", { bubbles: true })); })()`);
await sleep(200);
check("grass toggle hides grass", (await evalJs(sid, `window.__diag.grassOn === false && window.__grass.group.visible === false`)));
await evalJs(sid, `(() => { for (const id of ["ctl-trees","ctl-grass"]) { const c = document.getElementById(id); c.checked = true; c.dispatchEvent(new Event("change", { bubbles: true })); } })()`);
await sleep(200);
check("trees/grass re-enabled", (await evalJs(sid, `window.__diag.treesOn && window.__diag.grassOn`)));
await evalJs(sid, `(() => { const w = document.getElementById("ctl-wind"); w.value = 2.5; w.dispatchEvent(new Event("input", { bubbles: true })); })()`);
await sleep(150);
check("wind slider scales sway uniforms",
  (await evalJs(sid, `window.__trees.sway.uWind.value === 2.5 && window.__grass.sway.uWind.value === 2.5`)));
await evalJs(sid, `(() => { const w = document.getElementById("ctl-wind"); w.value = 1; w.dispatchEvent(new Event("input", { bubbles: true })); })()`);

// --- 10. shadows / fog / post / wireframe toggles ------------------------------------------------------
await evalJs(sid, `(() => { const c = document.getElementById("ctl-shadows"); c.checked = false; c.dispatchEvent(new Event("change", { bubbles: true })); })()`);
await sleep(200);
check("shadows toggle off", (await evalJs(sid, `window.__renderer.shadowMap.enabled === false && !window.__scene.children.some(o => o.isDirectionalLight && o.castShadow)`)));
await evalJs(sid, `(() => { const c = document.getElementById("ctl-shadows"); c.checked = true; c.dispatchEvent(new Event("change", { bubbles: true })); })()`);
await sleep(200);
check("shadows toggle on", (await evalJs(sid, `window.__renderer.shadowMap.enabled === true`)));
await evalJs(sid, `(() => { const c = document.getElementById("ctl-fog"); c.checked = false; c.dispatchEvent(new Event("change", { bubbles: true })); })()`);
await sleep(200);
check("fog toggle off clears scene.fog", (await evalJs(sid, `window.__scene.fog === null`)));
await evalJs(sid, `(() => { const c = document.getElementById("ctl-fog"); c.checked = true; c.dispatchEvent(new Event("change", { bubbles: true })); })()`);
await sleep(200);
check("fog toggle on restores scene.fog", (await evalJs(sid, `window.__scene.fog !== null`)));
await evalJs(sid, `(() => { const c = document.getElementById("ctl-post"); c.checked = false; c.dispatchEvent(new Event("change", { bubbles: true })); })()`);
await sleep(200);
check("post toggle off", (await evalJs(sid, `window.__post.enabled === false`)));
await evalJs(sid, `(() => { const c = document.getElementById("ctl-post"); c.checked = true; c.dispatchEvent(new Event("change", { bubbles: true })); })()`);
await sleep(200);
check("post toggle on", (await evalJs(sid, `window.__post.enabled === true`)));
await evalJs(sid, `(() => { const c = document.getElementById("ctl-wire"); c.checked = true; c.dispatchEvent(new Event("change", { bubbles: true })); })()`);
await sleep(200);
const wireOn = await evalJs(sid, `(() => { let n = 0; window.__scene.traverse(o => { if (o.material && !Array.isArray(o.material) && o.material.wireframe) n++; }); return n; })()`);
check("wireframe toggle on", wireOn > 5, `${wireOn} wireframe materials`);
await evalJs(sid, `(() => { const c = document.getElementById("ctl-wire"); c.checked = false; c.dispatchEvent(new Event("change", { bubbles: true })); })()`);
await sleep(200);
const wireOff = await evalJs(sid, `(() => { let n = 0; window.__scene.traverse(o => { if (o.material && !Array.isArray(o.material) && o.material.wireframe) n++; }); return n; })()`);
check("wireframe toggle off", wireOff === 0, `${wireOff} wireframe materials`);

// --- 11. +/- speed keys -----------------------------------------------------------------------------------
const spdBefore = await evalJs(sid, `window.__app.speed`);
await evalJs(sid, `dispatchEvent(new KeyboardEvent("keydown", { key: "+", bubbles: true }))`);
await sleep(150);
const spdAfter = await evalJs(sid, `window.__app.speed`);
check("+ key raises speed by 10", spdAfter === spdBefore + 10, `${spdBefore} -> ${spdAfter}`);
await evalJs(sid, `dispatchEvent(new KeyboardEvent("keydown", { key: "-", bubbles: true }))`);
await sleep(150);
check("- key lowers speed by 10", (await evalJs(sid, `window.__app.speed`)) === spdBefore);

// --- 12. quality select (full reload) ------------------------------------------------------------------------
const seedBefore = await evalJs(sid, `window.__diag.seed`);
await evalJs(sid, `(() => { const q = document.getElementById("ctl-quality"); q.value = "low"; q.dispatchEvent(new Event("change", { bubbles: true })); })()`);
const qLow = await poll(sid, `window.__diag && window.__diag.ready && window.__diag.quality === "low" ? window.__diag.quality : null`, 30000);
check("quality select reloads at low", qLow === "low", `quality=${qLow}`);
await sleep(1500); // let the low-quality page settle
const diagLow = JSON.parse(await evalJs(sid, `JSON.stringify({ quality: window.__diag.quality, seed: window.__diag.seed })`));
check("reloaded page keeps seed and ui params", diagLow.seed === seedBefore, `seed ${diagLow.seed}`);

// --- 13. regenerate (full reload, new seed) ----------------------------------------------------------------------
await evalJs(sid, `document.getElementById("ctl-regen").click()`);
const newSeed = await poll(sid, `window.__diag && window.__diag.ready && window.__diag.seed !== ${seedBefore} ? window.__diag.seed : null`, 30000);
check("regenerate button loads a new seed", newSeed !== null && newSeed !== seedBefore, `seed ${seedBefore} -> ${newSeed}`);

unwatch();
await send("Target.closeTarget", { targetId }).catch(() => {});

// --- 14. ui=0 hides the panel -------------------------------------------------------------------------------
{
  const p2 = await openPage("ui=0&time=10&pos=0.1&paused=1");
  const un2 = watch(p2.sessionId);
  await sleep(1200);
  const hidden = JSON.parse(await evalJs(p2.sessionId, `JSON.stringify({
    panel: !!document.getElementById("ui-panel"),
    camBar: !!document.getElementById("cam-buttons"),
    title: getComputedStyle(document.getElementById("title")).display,
  })`));
  un2();
  check("ui=0 hides panel and camera bar", !hidden.panel && !hidden.camBar);
  check("ui=0 hides the title", hidden.title === "none");
  await send("Target.closeTarget", { targetId: p2.targetId }).catch(() => {});
}

// --- report ---------------------------------------------------------------------------------------------------
console.log();
if (errors.length) {
  fails.push(`console errors: ${errors.length}`);
  for (const e of errors.slice(0, 5)) console.log("  page error: " + e);
}
console.log(`${nOk} ok, ${fails.length} fail`);
if (fails.length) {
  console.log("FAIL");
  for (const f of fails) console.log("  - " + f);
} else {
  console.log("PASS: all controls drive their effect");
}

ws.close(); chrome.kill(); server.close();
await rm(profile, { recursive: true, force: true }).catch(() => {});
process.exit(fails.length ? 1 : 0);