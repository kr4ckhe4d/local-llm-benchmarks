// Viewer for the masked warrior: turn, zoom, idle loop, live hair and cloth (physics.js). The model is /media/warrior/warrior.glb (meshopt + WebP).
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { Physics, Legs } from './physics.js';
import { Hair } from './hair.js';

const $ = id => document.getElementById(id), stage = $('stage');
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const fail = m => { $('load').hidden = false; $('msg').textContent = m; document.querySelector('#load i').hidden = true; };

let renderer;
try { renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: location.search.includes('still') }); }
catch (e) { fail('This browser can’t show 3D (WebGL is off).'); throw e; }
const small = matchMedia('(pointer: coarse)').matches || Math.min(screen.width, screen.height) < 600; // phones and tablets: lighter model
renderer.setPixelRatio(Math.min(devicePixelRatio, small ? 1.75 : 2));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.12;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
const canvas = renderer.domElement;
canvas.tabIndex = 0;
canvas.setAttribute('role', 'img');
canvas.setAttribute('aria-label', 'A masked warrior in 3D, holding a curved sword. Arrow keys turn it, plus and minus zoom.');
stage.append(canvas);

const scene = new THREE.Scene();
const pm = new THREE.PMREMGenerator(renderer);
scene.environment = pm.fromScene(new RoomEnvironment(), 0.03).texture;
scene.environmentIntensity = 0.6;
const key = new THREE.DirectionalLight(0xffe2bd, 3.1);
key.position.set(-2.2, 3.6, 2.8);
key.castShadow = true;
key.shadow.mapSize.setScalar(small ? 1024 : 2048);
Object.assign(key.shadow.camera, { left: -1.3, right: 1.3, top: 1.6, bottom: -1.3, near: 1, far: 9 });
key.shadow.bias = -0.0004; key.shadow.normalBias = 0.006; key.shadow.radius = 4;
key.target.position.set(0, 0.9, 0);
const rim = new THREE.DirectionalLight(0xff9a5c, 2.0); rim.position.set(2.6, 2.4, -2.8);
const cool = new THREE.DirectionalLight(0x9dbbe8, 0.7); cool.position.set(3, 1.2, 2.2);
const lamp = new THREE.DirectionalLight(0xffeedd, 1.15); // travels with the camera, so the back is never in the dark
scene.add(key, key.target, rim, cool, lamp, lamp.target);
const floor = new THREE.Mesh(new THREE.CircleGeometry(1.6, 64), new THREE.ShadowMaterial({ opacity: 0.5 }));
floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);

const camera = new THREE.PerspectiveCamera(30, 1, 0.05, 40);
const controls = new OrbitControls(camera, canvas);
Object.assign(controls, { enableDamping: true, dampingFactor: 0.08, enablePan: false, minDistance: 0.55, maxDistance: 7, maxPolarAngle: Math.PI * 0.56, autoRotateSpeed: 2.2 });

// target, direction (degrees round the figure, 0 = front), height angle, size that has to fit (w, h)
const VIEWS = { whole: [[0.07, 0.98, 0], -18, 3, 1.32, 2.1], mask: [[0, 1.66, 0.08], -26, 3, 0.66, 0.74], armour: [[0, 1.34, 0.05], 4, 6, 0.72, 0.56], back: [[0, 0.98, 0], 168, 5, 1.25, 2.1] };
let centre = new THREE.Vector3(), fly = null, current = 'whole';
function place(name) {
  const [t, az, el, w, h] = VIEWS[name], f = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
  const H = stage.clientHeight, pad = H - $('bar').offsetHeight; // the buttons' strip stays clear of the figure
  const dist = Math.max(h / 2 / f * (H / pad), w / 2 / (f * camera.aspect)) * 1.06, a = THREE.MathUtils.degToRad(az), e = THREE.MathUtils.degToRad(el);
  const target = new THREE.Vector3(...t).add(centre);
  target.y -= dist * f * (1 - pad / H);
  return { target, sph: new THREE.Spherical(dist, Math.PI / 2 - e, a) };
}
function go(name, now) {
  current = name; const to = place(name);
  if (now || calm) { controls.target.copy(to.target); camera.position.setFromSpherical(to.sph).add(to.target); controls.update(); fly = null; seenAz = null; return; }
  const from = new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target));
  let d = to.sph.theta - from.theta; d = Math.atan2(Math.sin(d), Math.cos(d));
  fly = { t: 0, from, d, to, target: controls.target.clone() };
}
controls.addEventListener('start', () => { fly = null; current = null; $('hint').style.opacity = 0; });
function resize() {
  const w = stage.clientWidth, h = stage.clientHeight; if (!w || !h) return;
  renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); if (current && mixer) go(current, true);
}
let mixer = null, action = null, playing = !calm, windy = false, gust = 0, phys = null, seenAz = null, fig0 = null, legs = null, hair = null;
const press = (b, on) => b.setAttribute('aria-pressed', on);
$('idle').onclick = () => { playing = !playing; press($('idle'), playing); };
$('wind').onclick = () => { windy = !windy; press($('wind'), windy); };
$('spin').onclick = () => { controls.autoRotate = !controls.autoRotate; current = null; press($('spin'), controls.autoRotate); };
document.querySelectorAll('[data-view]').forEach(b => b.onclick = () => { controls.autoRotate = false; press($('spin'), false); go(b.dataset.view); });
canvas.addEventListener('keydown', e => {
  const s = new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target)), k = e.key;
  if (k === 'ArrowLeft') s.theta -= 0.12; else if (k === 'ArrowRight') s.theta += 0.12;
  else if (k === 'ArrowUp') s.phi = Math.max(0.2, s.phi - 0.08); else if (k === 'ArrowDown') s.phi = Math.min(controls.maxPolarAngle, s.phi + 0.08);
  else if (k === '+' || k === '=') s.radius = Math.max(controls.minDistance, s.radius * 0.9); else if (k === '-') s.radius = Math.min(controls.maxDistance, s.radius * 1.1);
  else return;
  e.preventDefault(); fly = null; current = null; camera.position.setFromSpherical(s).add(controls.target);
});

const loader = new GLTFLoader(); loader.setMeshoptDecoder(MeshoptDecoder);
const q = new URLSearchParams(location.search);
const strands = fetch('/media/warrior/hair.bin').then(r => { if (!r.ok) throw new Error('hair.bin ' + r.status); return r.arrayBuffer(); });
strands.catch(() => {});
loader.load(`/media/warrior/warrior${small || q.has('lite') ? '-lite' : ''}.glb`, async g => {
  const fig = fig0 = g.scene; scene.add(fig); fig.updateMatrixWorld(true);
  const aniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  fig.traverse(o => {
    if (!o.isMesh) return;
    o.castShadow = true; o.receiveShadow = true; o.frustumCulled = false; // skinned bounds are the rest pose's
    for (const t of [o.material.map, o.material.normalMap]) if (t) t.anisotropy = aniso;
  });
  mixer = new THREE.AnimationMixer(fig); const clip = g.animations.find(a => a.name === 'Idle') || g.animations[0];
  clip.tracks = clip.tracks.filter(t => !/^mixamorigC_\d/.test(t.name)); action = mixer.clipAction(clip); action.play(); // the cloth's bones belong to the physics
  mixer.setTime(0); fig.updateMatrixWorld(true); // the physics starts from the pose the hair was draped in
  phys = new Physics(fig); const part = n => { const r = []; fig.getObjectByName(n).traverse(o => o.isSkinnedMesh && r.push(o)); return r; };
  legs = new Legs(fig, part('Body'), part('Costume'));
  try { hair = new Hair(fig, await strands, scene, small || q.has('lite')); } catch (e) { console.error(e); }
  mixer.setTime(+q.get('t') || 0); fig.updateMatrixWorld(true);
  const a = new THREE.Vector3(), b = new THREE.Vector3(), L = fig.getObjectByName('mixamorigLeftFoot'), R = fig.getObjectByName('mixamorigRightFoot');
  if (L && R) { L.getWorldPosition(a); R.getWorldPosition(b); centre.set((a.x + b.x) / 2 + 0.03, 0, (a.z + b.z) / 2 + 0.03); }
  floor.position.set(centre.x, 0.006, centre.z); key.position.add(centre); key.target.position.add(centre);
  $('bar').hidden = q.has('bare'); resize(); go(VIEWS[q.get('view')] ? q.get('view') : 'whole', true);
  if (q.has('still')) { playing = false; }
  press($('idle'), playing);
  try { await renderer.compileAsync(scene, camera); } catch (e) { /* it compiles on the first frame instead */ }
  $('load').hidden = true; $('hint').hidden = q.has('bare'); $('hint').style.bottom = $('bar').offsetHeight + 4 + 'px'; setTimeout(() => $('hint').style.opacity = 0, 6000);
  window.__ready = { clip: action.getClip().duration, get tri() { return renderer.info.render.triangles; }, get calls() { return renderer.info.render.calls; }, get fps() { return fps; }, camera, controls, mixer, fig, phys, legs, hair, THREE, pause: v => { frozen = v; }, draw: () => renderer.render(scene, camera) };
}, e => { if (e.total) $('pct').style.width = (100 * e.loaded / e.total).toFixed(0) + '%'; }, e => { console.error(e); fail('The model didn’t load. Check the connection and reload the page.'); });

let last = performance.now(), fps = 0, visible = true, frozen = false;
new IntersectionObserver(x => { visible = x[0].isIntersecting; }).observe(stage);
new ResizeObserver(resize).observe(stage); resize();
renderer.setAnimationLoop(() => {
  const now = performance.now(), dt = Math.min((now - last) / 1000, 0.1); last = now; if (!mixer || !visible || frozen) return;
  fps = fps * 0.95 + 0.05 / Math.max(dt, 1e-3);
  if (playing) mixer.update(dt);
  if (fly) {
    fly.t = Math.min(1, fly.t + dt / 0.9); const k = fly.t * fly.t * (3 - 2 * fly.t), { from, to, d } = fly;
    controls.target.lerpVectors(fly.target, to.target, k);
    camera.position.setFromSpherical(new THREE.Spherical(from.radius + (to.sph.radius - from.radius) * k, from.phi + (to.sph.phi - from.phi) * k, from.theta + d * k)).add(controls.target);
    if (fly.t >= 1) fly = null;
  }
  controls.update(dt); simulate(dt); lamp.position.copy(camera.position).y += 1.2; lamp.target.position.copy(controls.target);
  renderer.render(scene, camera);
});

// wind blows across the view; a light breeze runs with the idle. Turning the view turns the figure, as far as the cloth can tell.
const right = new THREE.Vector3(), ahead = new THREE.Vector3();
function simulate(dt) {
  const az = controls.getAzimuthalAngle(); let yaw = seenAz === null ? 0 : Math.atan2(Math.sin(az - seenAz), Math.cos(az - seenAz)); seenAz = az;
  gust += ((windy ? 9 : playing ? 0.5 : 0) - gust) * (1 - Math.exp(-dt * 1.6));
  right.setFromMatrixColumn(camera.matrixWorld, 0); camera.getWorldDirection(ahead); ahead.y = 0; ahead.normalize();
  phys.wind.copy(right).multiplyScalar(0.92).addScaledVector(ahead, 0.38); phys.gust = gust;
  fig0.updateMatrixWorld(true); phys.step(dt, yaw); legs.update(); if (hair) { hair.pixel(camera, renderer.domElement.height); hair.step(dt, yaw, phys.wind, gust); }
}
