#!/usr/bin/env node
// Controls check for acceptance check 10 in .ai/project.md: every control in
// the panel (src/ui.js) is driven through the DOM (value + input/change/click,
// or a synthetic KeyboardEvent) and its effect is asserted through
// window.__diag / window.__three. The quality select reloads the page with new
// URL params (chain resolution and shadow map size are build-time), so the
// script re-waits for readiness after it.
//
// Usage: node tools/check-controls.mjs [--wait 2000]
// Prints one line per control, then PASS/FAIL. Exit code 1 on any failure.
// Drives headless Chrome over CDP the same way tools/check-scene.mjs does.
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { readFile, mkdtemp, rm } from "node:fs/promises";
import { join, extname, resolve, dirname } from "node:path";
import { tmpdir } from "node:os";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(`--${k}`); return i >= 0 ? +args[i + 1] : d; };
const W = 1600, H = 900;
const WAIT = opt("wait", 2000);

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
/** wait until the light crossfade (~2 s, real time even when paused) is done */
async function noFade(timeoutMs = 5000) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeoutMs) {
    if (!(await evalJs("window.__three.lighting.fading"))) return;
    await sleep(150);
  }
  throw new Error("light crossfade did not finish");
}
const key = (k) => evalJs(`dispatchEvent(new KeyboardEvent("keydown",{key:${JSON.stringify(k)},bubbles:true}))`);
const setCheck = (id, v) => evalJs(`(()=>{const e=document.getElementById("${id}");e.checked=${v};e.dispatchEvent(new Event("change",{bubbles:true}))})()`);
const setRange = (id, v) => evalJs(`(()=>{const e=document.getElementById("${id}");e.value="${v}";e.dispatchEvent(new Event("input",{bubbles:true}))})()`);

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
await load("ui=1&paused=1&cam=hero&light=sunset&t=40");

await test("panel + title present", async () => {
  const n = await evalJs(`document.querySelectorAll("#ui-panel #cambar button").length`);
  assert(n === 8, `#cambar has ${n} buttons, want 8`);
  assert(await evalJs(`getComputedStyle(document.getElementById("ui-panel")).display !== "none"`), "panel hidden");
  const title = await evalJs(`document.querySelector("#title .name").textContent`);
  const sub = await evalJs(`document.querySelector("#title .sub").textContent`);
  assert(title === "Skyharbour International", `title "${title}"`);
  assert(/SKH/.test(sub), `subtitle "${sub}"`);
  return "8 camera buttons, title + subtitle";
});

await test("light toggle button: sunset -> day end state", async () => {
  await evalJs(`document.getElementById("ctl-light").click()`);
  await frames();
  assert((await evalJs("window.__three.params.light")) === "day", "params.light not day");
  await noFade();
  await frames();
  const d = await diag();
  assert(d.light === "day", `diag.light ${d.light}`);
  assert(d.sunElevationDeg >= 45, `sunElevationDeg ${d.sunElevationDeg} at day`);
  assert(d.lightsOn === false, "lightsOn still true at day");
  await evalJs(`document.getElementById("ctl-light").click()`);
  await noFade();
  await frames();
  const d2 = await diag();
  assert(d2.light === "sunset", `diag.light ${d2.light}`);
  assert(d2.sunElevationDeg >= 3 && d2.sunElevationDeg <= 12, `sunElevationDeg ${d2.sunElevationDeg} at sunset`);
  assert(d2.lightsOn === true, "lightsOn false at sunset");
  return `day el ${d.sunElevationDeg} lightsOn ${d.lightsOn} -> sunset el ${d2.sunElevationDeg}`;
});

await test("D key toggles day/sunset", async () => {
  await key("d");
  assert((await evalJs("window.__three.params.light")) === "day", "D did not switch to day");
  await noFade();
  await key("d");
  assert((await evalJs("window.__three.params.light")) === "sunset", "D did not switch back");
  await noFade();
  await frames();
  assert((await diag()).light === "sunset", "diag.light not sunset after D D");
  return "day -> sunset via D";
});

await test("camera buttons + keys 1-8 + .on sync", async () => {
  await evalJs(`document.querySelector('#cambar button[data-cam="tower"]').click()`);
  await frames();
  assert((await diag()).cam === "tower", "cam not tower after button click");
  await key("3"); // apron
  await frames();
  assert((await diag()).cam === "apron", "cam not apron after key 3");
  await sleep(500); // the .on sync runs on the 400 ms stats interval
  const on = await evalJs(`document.querySelector('#cambar button[data-cam="apron"]').classList.contains("on")`);
  assert(on, ".on class not synced on the apron button");
  await key("8"); // free
  await frames();
  assert((await diag()).cam === "free", "cam not free after key 8");
  await evalJs(`document.querySelector('#cambar button[data-cam="hero"]').click()`);
  await frames();
  assert((await diag()).cam === "hero", "cam not hero after button click");
  return "tower(btn) -> apron(key 3) -> free(key 8) -> hero(btn)";
});

await test("auto-orbit toggle + speed slider", async () => {
  await setCheck("ctl-autoorbit", false);
  assert((await evalJs("window.__three.cameras.autoOrbit")) === false, "autoOrbit still true");
  await setRange("ctl-orbitspeed", 2.5);
  const v = await evalJs("window.__three.cameras.orbitSpeed");
  assert(v === 2.5, `cameras.orbitSpeed ${v} != 2.5`);
  await setCheck("ctl-autoorbit", true);
  await setRange("ctl-orbitspeed", 1);
  return "off/on, speed 2.5 -> 1";
});

await test("ops speed 0 freezes, 2x doubles; Space pauses", async () => {
  await evalJs(`document.getElementById("ctl-play").click()`); // unpause
  const paused0 = await evalJs("window.__three.params.paused");
  assert(paused0 === false, "params.paused still true after play click");
  await setRange("ctl-opsspeed", 0);
  const frozen = await evalJs(`new Promise(r=>{const t0=window.__diag.opsTime;setTimeout(()=>r(window.__diag.opsTime===t0),700)})`);
  assert(frozen, "opsTime moved at 0x speed");
  await setRange("ctl-opsspeed", 2);
  const dt2 = await evalJs(`new Promise(r=>{const t0=window.__diag.opsTime;setTimeout(()=>r(window.__diag.opsTime-t0),1000)})`);
  assert(dt2 > 1.3 && dt2 < 2.9, `ops advanced ${dt2.toFixed(2)} s in 1 s at 2x`);
  await key(" "); // Space pauses
  const p2 = await evalJs("window.__three.params.paused");
  assert(p2 === true, "Space did not pause");
  await frames();
  const t2 = (await diag()).opsTime;
  await sleep(700);
  const t3 = (await diag()).opsTime;
  assert(t2 === t3, `opsTime moved while paused (${t2} -> ${t3})`);
  await setRange("ctl-opsspeed", 1);
  return `0x frozen, 2x -> ${dt2.toFixed(2)} s/s, Space paused`;
});

await test("shadows toggle", async () => {
  await setCheck("ctl-shadows", false);
  assert((await evalJs("window.__three.renderer.shadowMap.enabled")) === false, "shadowMap still enabled");
  assert((await evalJs("window.__three.lighting.sun.castShadow")) === false, "sun still casting");
  await setCheck("ctl-shadows", true);
  assert((await evalJs("window.__three.renderer.shadowMap.enabled")) === true, "shadowMap not re-enabled");
  return "off/on";
});

await test("post toggle changes the render path", async () => {
  const before = (await diag()).drawCalls;
  await setCheck("ctl-post", false);
  await frames();
  assert((await evalJs("window.__three.post.enabled")) === false, "post still enabled");
  const after = (await diag()).drawCalls;
  assert(after > 0, "no draw calls with post off");
  await setCheck("ctl-post", true);
  await frames();
  assert((await evalJs("window.__three.post.enabled")) === true, "post not re-enabled");
  return `scene calls ${before} (post on) -> ${after} (post off) -> on`;
});

await test("dof + bloom pass toggles", async () => {
  await setCheck("ctl-dof", false);
  assert((await evalJs("window.__three.post.passes.tiltPass.enabled")) === false, "tiltPass still enabled");
  await setCheck("ctl-bloom", false);
  assert((await evalJs("window.__three.post.passes.bloomPass.enabled")) === false, "bloomPass still enabled");
  await setCheck("ctl-dof", true);
  await setCheck("ctl-bloom", true);
  return "tilt + bloom off/on";
});

await test("airport lights toggle", async () => {
  await setCheck("ctl-aplights", false);
  await frames();
  assert((await evalJs("window.__three.airportLights.group.visible")) === false, "light group still visible");
  assert((await diag()).lightsOn === false, "diag.lightsOn still true with lights off");
  await setCheck("ctl-aplights", true);
  await frames();
  assert((await diag()).lightsOn === true, "lightsOn not restored");
  return "group hidden, lightsOn false -> restored";
});

await test("traffic toggle", async () => {
  await setCheck("ctl-traffic", false);
  assert((await evalJs("window.__three.traffic.group.visible")) === false, "traffic group still visible");
  await setCheck("ctl-traffic", true);
  assert((await evalJs("window.__three.traffic.group.visible")) === true, "traffic not restored");
  return "hidden/restored";
});

await test("cutaway interior lights toggle", async () => {
  await setCheck("ctl-cutawaylights", false);
  const off = await evalJs(`(()=>{let n=0;window.__three.scene.traverse(o=>{if(o.isPointLight&&!o.visible)n++});return n})()`);
  assert(off >= 5, `only ${off} point lights hidden`);
  assert((await evalJs("window.__three.underground.lightsOn")) === false, "underground.lightsOn still true");
  await setCheck("ctl-cutawaylights", true);
  assert((await evalJs("window.__three.underground.lightsOn")) === true, "cutaway lights not restored");
  return `${off} point lights off -> on`;
});

await test("wireframe wires the scene but not additive glow", async () => {
  await setCheck("ctl-wire", true);
  const n = await evalJs(`(()=>{let n=0,w=0;window.__three.scene.traverse(o=>{if(!o.material)return;const ms=Array.isArray(o.material)?o.material:[o.material];for(const m of ms){if(m.wireframe)n++;if(m.blending===2&&m.wireframe)w++}});return n+"/"+w})()`);
  const [wired, additive] = n.split("/").map(Number);
  assert(wired > 5, `only ${wired} wireframed materials`);
  assert(additive === 0, `${additive} additive materials got wireframed`);
  await setCheck("ctl-wire", false);
  return `${wired} materials wired, ${additive} additive skipped`;
});

// quality reloads the page: wait for readiness after the change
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

// --- report ----------------------------------------------------------------------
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