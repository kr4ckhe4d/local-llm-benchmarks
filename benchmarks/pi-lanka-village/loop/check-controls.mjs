#!/usr/bin/env node
// Controls check for acceptance check 10 in .ai/project.md: every control in
// the panel (src/ui.js) is driven through the DOM (value + input/change/click,
// or a synthetic KeyboardEvent) and its effect is asserted through
// window.__diag / window.__three. Quality and regenerate reload the page with
// new URL params, so the script re-waits for readiness after those.
//
// Usage: node tools/check-controls.mjs [--wait 3000]
// Prints one line per control, then PASS/FAIL. Exit code 1 on any failure.
// Drives headless Chrome over CDP the same way tools/check-scene.mjs does.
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
const WAIT = opt("wait", 3000);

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

// --- Chrome over CDP (same flags as shot.mjs / check-scene.mjs) --------------
const profile = await mkdtemp(join(tmpdir(), "ctrl-chrome-"));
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

const { targetId } = await send("Target.createTarget", { url: "about:blank" });
const { sessionId: sid } = await send("Target.attachToTarget", { targetId, flatten: true });
const errors = [];
listeners.push(m => {
  if (m.sessionId !== sid) return;
  if (m.method === "Runtime.consoleAPICalled" && (m.params.type === "error" || m.params.type === "assert"))
    errors.push("console.error: " + m.params.args.map(a => a.value ?? a.description ?? "").join(" "));
  if (m.method === "Runtime.exceptionThrown")
    errors.push("exception: " + (m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text));
});
await send("Runtime.enable", {}, sid);
await send("Page.enable", {}, sid);
await send("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 1, mobile: false }, sid);

const evalJs = async (expression) => {
  const r = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true }, sid);
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  return r.result.value;
};
const diag = () => evalJs("JSON.parse(JSON.stringify(window.__diag))");
/** two rAFs so main.js has run at least one frame with the new state */
const frames = () => evalJs("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))");

async function load(query) {
  await send("Page.navigate", { url: `http://127.0.0.1:${port}/index.html?${query}` }, sid);
  const ready = await evalJs(
    `new Promise(r=>{const t0=performance.now();(function w(){const d=window.__diag;if(d&&d.ready)return r(true);performance.now()-t0>25000?r(false):requestAnimationFrame(w)})()})`);
  if (!ready) throw new Error("page not ready within 25 s");
  await sleep(WAIT);
}

// --- test bookkeeping ----------------------------------------------------------
const rows = [];
async function test(name, fn) {
  try {
    const detail = await fn();
    rows.push({ name, ok: true, detail: detail ?? "" });
  } catch (e) {
    rows.push({ name, ok: false, detail: e.message });
  }
  const r = rows[rows.length - 1];
  console.log(`${r.ok ? "ok  " : "FAIL"}  ${r.name}${r.detail ? "  — " + r.detail : ""}`);
}
const assert = (cond, msg) => { if (!cond) throw new Error(msg); };

// --- run -------------------------------------------------------------------------
console.log(`check-controls: panel driven through the DOM, wait ${WAIT} ms\n`);
await load("ui=1&paused=1&cam=bund&time=10");

await test("panel exists with 7 camera buttons", async () => {
  const n = await evalJs(`document.querySelectorAll("#ui-panel #cambar button").length`);
  assert(n === 7, `#cambar has ${n} buttons, want 7`);
  assert(await evalJs(`getComputedStyle(document.getElementById("ui-panel")).display !== "none"`), "panel hidden");
  return "7 buttons, panel visible";
});

await test("time slider sets the day (and dusk lamps follow)", async () => {
  await evalJs(`(()=>{const e=document.getElementById("ctl-time");e.value="18.5";e.dispatchEvent(new Event("input",{bubbles:true}))})()`);
  await frames();
  const d = await diag();
  assert(Math.abs(d.time - 18.5) < 0.11, `__diag.time ${d.time} != 18.5`);
  assert(d.lampsLit > 0, `lampsLit ${d.lampsLit} at 18.5`);
  return `time ${d.time}, lampsLit ${d.lampsLit}`;
});

await test("camera buttons + keys 1-7 switch the camera", async () => {
  await evalJs(`document.querySelector('#cambar button[data-cam="temple"]').click()`);
  await frames();
  assert((await diag()).cam === "temple", "cam not temple after button click");
  await evalJs(`dispatchEvent(new KeyboardEvent("keydown",{key:"3",bubbles:true}))`);
  await frames();
  assert((await diag()).cam === "paddy", "cam not paddy after key 3");
  const on = await evalJs(`document.querySelector('#cambar button[data-cam="paddy"]').classList.contains("on")`);
  assert(on, ".on class not synced on the paddy button");
  await evalJs(`document.querySelector('#cambar button[data-cam="bund"]').click()`);
  await frames();
  return "temple -> paddy(key) -> bund";
});

await test("walk speed slider", async () => {
  await evalJs(`(()=>{const e=document.getElementById("ctl-walk");e.value="4";e.dispatchEvent(new Event("input",{bubbles:true}))})()`);
  const v = await evalJs("window.__three.cameras.walkSpeed");
  assert(v === 4, `cameras.walkSpeed ${v} != 4`);
  return "4 m/s";
});

await test("wind slider drives the sway uniforms", async () => {
  await evalJs(`(()=>{const e=document.getElementById("ctl-wind");e.value="2.5";e.dispatchEvent(new Event("input",{bubbles:true}))})()`);
  const v = await evalJs("window.__three.cover.sway.uWind.value");
  assert(v === 2.5, `cover uWind ${v} != 2.5`);
  return "uWind 2.5";
});

await test("play/pause resumes then Space freezes the day cycle", async () => {
  const t0 = (await diag()).time;
  await evalJs(`document.getElementById("ctl-dayplay").click()`);
  const paused0 = await evalJs("window.__three.params.paused");
  assert(paused0 === false, "params.paused still true after play click");
  await sleep(1300);
  const t1 = (await diag()).time;
  assert(t1 !== t0, `time frozen while playing (${t0})`);
  await evalJs(`dispatchEvent(new KeyboardEvent("keydown",{key:" ",bubbles:true}))`);
  const p2 = await evalJs("window.__three.params.paused");
  assert(p2 === true, "Space did not pause");
  await frames();
  const t2 = (await diag()).time;
  await sleep(900);
  const t3 = (await diag()).time;
  assert(t2 === t3, `time moved while paused (${t2} -> ${t3})`);
  return `${t0} -> ${t1} playing, frozen at ${t3}`;
});

await test("shadows toggle", async () => {
  await evalJs(`(()=>{const e=document.getElementById("ctl-shadows");e.checked=false;e.dispatchEvent(new Event("change",{bubbles:true}))})()`);
  assert((await evalJs("window.__three.renderer.shadowMap.enabled")) === false, "shadowMap still enabled");
  await evalJs(`(()=>{const e=document.getElementById("ctl-shadows");e.checked=true;e.dispatchEvent(new Event("change",{bubbles:true}))})()`);
  assert((await evalJs("window.__three.renderer.shadowMap.enabled")) === true, "shadowMap not re-enabled");
  return "off/on";
});

await test("post toggle changes the render path", async () => {
  const before = (await diag()).drawCalls;
  await evalJs(`(()=>{const e=document.getElementById("ctl-post");e.checked=false;e.dispatchEvent(new Event("change",{bubbles:true}))})()`);
  await frames();
  assert((await evalJs("window.__three.post.enabled")) === false, "post still enabled");
  const after = (await diag()).drawCalls;
  assert(after > 0, "no draw calls with post off");
  await evalJs(`(()=>{const e=document.getElementById("ctl-post");e.checked=true;e.dispatchEvent(new Event("change",{bubbles:true}))})()`);
  return `scene calls ${before} -> ${after} (post off) -> on`;
});

await test("fog toggle", async () => {
  await evalJs(`(()=>{const e=document.getElementById("ctl-fog");e.checked=false;e.dispatchEvent(new Event("change",{bubbles:true}))})()`);
  assert((await evalJs("window.__three.scene.fog === null")), "scene.fog not null");
  await evalJs(`(()=>{const e=document.getElementById("ctl-fog");e.checked=true;e.dispatchEvent(new Event("change",{bubbles:true}))})()`);
  assert((await evalJs("window.__three.scene.fog !== null")), "scene.fog not restored");
  return "null/restored";
});

await test("trees + rice + life visibility toggles", async () => {
  await evalJs(`(()=>{const e=document.getElementById("ctl-trees");e.checked=false;e.dispatchEvent(new Event("change",{bubbles:true}))})()`);
  assert((await evalJs("window.__three.trees.group.visible")) === false, "trees group still visible");
  await evalJs(`(()=>{const e=document.getElementById("ctl-rice");e.checked=false;e.dispatchEvent(new Event("change",{bubbles:true}))})()`);
  const rice = await evalJs(`(()=>{let v=null;window.__three.paddy.group.traverse(o=>{if(o.name==="rice")v=o.visible});return v})()`);
  assert(rice === false, "rice mesh still visible");
  await evalJs(`(()=>{const e=document.getElementById("ctl-life");e.checked=false;e.dispatchEvent(new Event("change",{bubbles:true}))})()`);
  assert((await evalJs("window.__three.life.group.visible")) === false, "life group still visible");
  // back on for the rest of the run
  for (const id of ["ctl-trees", "ctl-rice", "ctl-life"])
    await evalJs(`(()=>{const e=document.getElementById("${id}");e.checked=true;e.dispatchEvent(new Event("change",{bubbles:true}))})()`);
  return "trees/rice/life hidden then restored";
});

await test("lamps toggle kills the pahana and lampsLit", async () => {
  await evalJs(`(()=>{const e=document.getElementById("ctl-lamps");e.checked=false;e.dispatchEvent(new Event("change",{bubbles:true}))})()`);
  await frames();
  const d = await diag();
  const vis = await evalJs("window.__three.lamps.group.visible");
  assert(vis === false, "lamps group still visible");
  assert(d.lampsLit === 0, `lampsLit ${d.lampsLit} with lamps off`);
  await evalJs(`(()=>{const e=document.getElementById("ctl-lamps");e.checked=true;e.dispatchEvent(new Event("change",{bubbles:true}))})()`);
  await frames();
  assert((await diag()).lampsLit > 0, "lampsLit not restored");
  return `lampsLit 0 -> ${ (await diag()).lampsLit}`;
});

await test("vesak lanterns + poya toggles", async () => {
  await evalJs(`(()=>{const e=document.getElementById("ctl-lanterns");e.checked=true;e.dispatchEvent(new Event("change",{bubbles:true}))})()`);
  await frames();
  assert((await evalJs("window.__three.lamps.lanternMesh.visible")) === true, "lantern shades not visible");
  await evalJs(`(()=>{const e=document.getElementById("ctl-poya");e.checked=true;e.dispatchEvent(new Event("change",{bubbles:true}))})()`);
  // the moon only shows at night: jump to 22 as well
  await evalJs(`(()=>{const e=document.getElementById("ctl-time");e.value="22";e.dispatchEvent(new Event("input",{bubbles:true}))})()`);
  await frames();
  assert((await diag()).poya === true, "__diag.poya not true");
  assert((await evalJs("window.__three.skySys.moon.visible")) === true, "moon not visible with poya at 22");
  assert((await evalJs("window.__three.skySys.poyaFill.visible")) === true, "poyaFill not lit");
  return "lanterns on, poya on (moon at 22)";
});

await test("wireframe toggle wires the scene but not the sky/water", async () => {
  await evalJs(`(()=>{const e=document.getElementById("ctl-wire");e.checked=true;e.dispatchEvent(new Event("change",{bubbles:true}))})()`);
  const n = await evalJs(`(()=>{let n=0;window.__three.scene.traverse(o=>{if(o.material&&!Array.isArray(o.material)&&o.material.wireframe)n++});return n})()`);
  assert(n > 5, `only ${n} wireframed materials`);
  const skyW = await evalJs("window.__three.skySys.sky.material.wireframe");
  const waterW = await evalJs("window.__three.tank.water.material.wireframe");
  assert(skyW === false && waterW === false, `sky/water wireframed (${skyW}/${waterW})`);
  await evalJs(`(()=>{const e=document.getElementById("ctl-wire");e.checked=false;e.dispatchEvent(new Event("change",{bubbles:true}))})()`);
  return `${n} materials wired, sky+water skipped`;
});

await test("N jumps day/night", async () => {
  const t0 = (await diag()).time;
  await evalJs(`dispatchEvent(new KeyboardEvent("keydown",{key:"n",bubbles:true}))`);
  await frames(); // __diag.time only refreshes on the next frame
  const t1 = (await diag()).time;
  assert(t1 === 22 || t1 === 12, `time ${t1} after N`);
  assert(t1 !== t0, "N did not change the time");
  await evalJs(`dispatchEvent(new KeyboardEvent("keydown",{key:"n",bubbles:true}))`);
  return `${t0} -> ${t1} -> ${(await diag()).time}`;
});

// quality + regenerate reload the page: wait for readiness after each click
await test("quality select reloads with quality=low", async () => {
  await evalJs(`(()=>{const e=document.getElementById("ctl-quality");e.value="low";e.dispatchEvent(new Event("change",{bubbles:true}))})()`);
  await sleep(1200);
  let q = null;
  for (let i = 0; i < 40 && q !== "low"; i++) {
    await sleep(500);
    try { q = await evalJs("window.__diag && window.__diag.ready ? window.__diag.quality : null"); } catch { /* navigating */ }
  }
  assert(q === "low", `quality after reload: ${q}`);
  return "reloaded, __diag.quality = low";
});

await test("regenerate reloads with a new seed", async () => {
  const old = await evalJs("window.__diag.seed");
  await evalJs(`document.getElementById("ctl-regen").click()`);
  await sleep(1200);
  let seed = null;
  for (let i = 0; i < 40 && seed === null; i++) {
    await sleep(500);
    try { seed = await evalJs("window.__diag && window.__diag.ready ? window.__diag.seed : null"); } catch { /* navigating */ }
  }
  assert(seed !== null && seed !== old, `seed after regen: ${seed} (was ${old})`);
  return `seed ${old} -> ${seed}`;
});

// --- report ----------------------------------------------------------------------
const pad = (s, n) => String(s).padEnd(n);
console.log();
const failed = rows.filter(r => !r.ok);
if (errors.length) {
  console.log(`page errors: ${errors.length}`);
  for (const e of errors.slice(0, 10)) console.log("  - " + e);
}
if (failed.length || errors.length) {
  console.log(`FAIL (${failed.length + errors.length})`);
  for (const f of failed) console.log(`  - ${f.name}: ${f.detail}`);
} else {
  console.log(`PASS: all ${rows.length} controls work, 0 page errors`);
}

ws.close(); chrome.kill(); server.close();
await rm(profile, { recursive: true, force: true }).catch(() => {});
process.exit(failed.length || errors.length ? 1 : 0);