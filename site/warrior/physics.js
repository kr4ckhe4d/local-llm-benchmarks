// The skirt: chains of points (one chain per bone chain in the model) moved by a small position-based simulation. The hair is in hair.js.
// It works in the figure's own frame. Turning the view counts as turning the figure, so the cloth lags and then catches up.
import * as THREE from 'three';
const V = () => new THREE.Vector3(), UP = new THREE.Vector3(0, 1, 0);
// w: how fast a piece returns to the way it hangs (1/s), inner: friction inside the cloth, flat / edge: air drag across and along the cloth (1/s).
// Together they are close to critical damping, so the cloth swings once and comes to rest: no jelly. swing: largest angle (degrees)
const KIND = { C: { root: 'Hips', w: [15, 9, 6, 4.9, 4.3, 3.9, 3.7], inner: 2.1, flat: 4, edge: 0.7, swing: 56, margin: 0.032 } };

export class Physics {
  constructor(fig) {
    const bone = n => fig.getObjectByName('mixamorig' + n); this.fig = fig; this.sets = []; this.t = 0; this.wind = new THREE.Vector3(); this.gust = 0; this.turn = 0;
    fig.updateMatrixWorld(true);
    for (const k of ['C']) {
      const cfg = KIND[k], root = bone(cfg.root), chains = [];
      for (let j = 0; bone(`${k}_${j}_0`); j++) { const c = []; for (let i = 0; bone(`${k}_${j}_${i}`); i++) c.push(bone(`${k}_${j}_${i}`)); chains.push(c); }
      const pts = [];
      chains.forEach((c, j) => c.forEach((b, i) => pts.push({ b, j, i, last: i === c.length - 1, local: b.position.clone(), q0: b.quaternion.clone(), x: b.getWorldPosition(V()), o: V(), v: V(), rest: V(), a: V(), z: V(), r: V(), h: V(), lim: [] })));
      const n = chains[0].length, set = { k, cfg, root, pts, n, m: chains.length, links: [], q: new THREE.Quaternion(), p0: new THREE.Matrix4(), p1: new THREE.Matrix4(), seen: false };
      for (const p of pts) { p.up = p.i ? pts[p.j * n + p.i - 1] : null; if (p.up) { p.off = p.local.clone().sub(p.up.local); p.len = p.off.length(); p.up.down = p; } p.rest.copy(p.x); p.seg = new THREE.Quaternion(); }
      const link = (a, b, pull, push, ring) => set.links.push({ a, b, d: a.x.distanceTo(b.x), lim: [], pull, push, ring });
      const pt = (j, i) => pts[((j + set.m) % set.m) * n + i]; // a closed ring that can't stretch but folds freely, and a little resistance to shear
      for (const p of pts) if (p.i) { link(p, pt(p.j + 1, p.i), 1, 0.06, true); if (p.i < n - 1) { link(p, pt(p.j + 1, p.i + 1), 0.25, 0.03); link(p, pt(p.j - 1, p.i + 1), 0.25, 0.03); } }
      this.sets.push(set);
    }
    // the body as capsules: ends are bones, or points fixed to one bone
    const on = (b, x, y, z) => { const o = bone(b); return { o, l: o.worldToLocal(new THREE.Vector3(x, z, -y)) }; }, at = n => ({ o: bone(n), l: V() });   // x, y, z as in Blender
    this.caps = [
      [at('LeftUpLeg'), at('LeftLeg'), 0.1, 'C'], [at('LeftLeg'), at('LeftFoot'), 0.078, 'C'], [at('RightUpLeg'), at('RightLeg'), 0.1, 'C'], [at('RightLeg'), at('RightFoot'), 0.078, 'C'], [at('LeftUpLeg'), at('RightUpLeg'), 0.125, 'C'],
      [on('Hips', -0.08, -0.165, 0.97), on('Hips', -0.08, -0.160, 0.66), 0.045, 'C'],
    ].map(([a, b, r, k]) => ({ a, b, r, k, p: V(), q: V(), dir: V(), l2: 0 }));
    this.place(); const d = V();
    for (const s of this.sets) { const caps = this.caps.filter(c => c.k === s.k); s.caps = caps; for (const o of [...s.pts, ...s.links]) { const x = o.x || V().addVectors(o.a.x, o.b.x).multiplyScalar(0.5); o.lim = caps.map(c => Math.min(c.r + s.cfg.margin, this.away(c, x, d) * 0.985)); } }
    this.axis = V().setFromMatrixPosition(bone('Hips').matrixWorld);
  }
  place() { for (const c of this.caps) { c.p.copy(c.a.l).applyMatrix4(c.a.o.matrixWorld); c.q.copy(c.b.l).applyMatrix4(c.b.o.matrixWorld); c.dir.subVectors(c.q, c.p); c.l2 = c.dir.lengthSq() || 1e-9; } }
  away(c, x, d) { d.subVectors(x, c.p); const t = Math.min(1, Math.max(0, d.dot(c.dir) / c.l2)); d.addScaledVector(c.dir, -t); return d.length(); }
  reset() { for (const s of this.sets) s.seen = false; }
  // dt seconds; yaw: how far the view went round the figure since the last call (radians)
  step(dt, yaw = 0) {
    if (dt <= 0) return; const n = Math.max(1, Math.ceil(dt * 120)), h = dt / n, top = 7 * h, d = V(), e = V(), w = V(), goal = V(), q = new THREE.Quaternion(), q2 = new THREE.Quaternion(), pos = V(), scl = V();
    this.place();
    for (const s of this.sets) { s.p1.copy(s.root.matrixWorld); if (!s.seen) { s.p0.copy(s.p1); s.seen = true; for (const p of s.pts) { p.x.copy(p.local).applyMatrix4(s.p1); p.v.set(0, 0, 0); } } s.p1.decompose(pos, s.q, scl); for (const p of s.pts) { p.a.copy(p.local).applyMatrix4(s.p0); p.z.copy(p.local).applyMatrix4(s.p1); p.seg.copy(s.q); } }
    const spin = Math.max(-top, Math.min(top, yaw / n)), cs = Math.cos(spin), sn = Math.sin(spin), ax = this.axis.x, az = this.axis.z;
    for (let k = 1; k <= n; k++) {
      this.t += h; const t = this.t;
      for (const s of this.sets) {
        const { cfg, pts, links } = s, kin = 1 - Math.exp(-cfg.inner * h), kflat = 1 - Math.exp(-cfg.flat * h), kedge = Math.exp(-cfg.edge * h), cosMax = Math.cos(cfg.swing * Math.PI / 180), sinMax = Math.sin(cfg.swing * Math.PI / 180);
        for (const p of pts) {
          p.rest.lerpVectors(p.a, p.z, k / n);
          if (!p.i) { p.o.copy(p.rest); p.x.copy(p.rest); continue; }
          p.h.copy(p.x); if (spin) { const x = p.x.x - ax, z = p.x.z - az, vx = p.v.x, vz = p.v.z; p.x.x = ax + x * cs + z * sn; p.x.z = az - x * sn + z * cs; p.v.x = vx * cs + vz * sn; p.v.z = -vx * sn + vz * cs; }
          p.r.set(0, 0, 0); if (spin) p.r.set((p.h.x - p.x.x) / h, 0, (p.h.z - p.x.z) / h);   // the speed of a point that turns with the figure
          p.o.copy(p.x);
          // pulled towards its own shape, hanging from the piece above
          q.copy(s.q).slerp(p.up.up ? p.up.up.seg : s.q, 0.55); goal.copy(p.off).applyQuaternion(q).add(p.up.x); const W = cfg.w[p.i - 1] ** 2; p.v.addScaledVector(d.subVectors(goal, p.x), W * h);
          // wind: gusts that travel across the figure; cloth catches it on its face
          const ph = this.wind.x * p.x.x + this.wind.z * p.x.z, g = this.gust * (0.2 + 0.8 * p.i / (s.n - 1)) * Math.max(0.05, 0.66 + 0.34 * Math.sin(0.8 * t - 1.6 * ph) + 0.26 * Math.sin(2.3 * t + 1.7 - 9 * ph + 5 * p.x.y));
          const b = s.pts[((p.j + 1) % s.m) * s.n + p.i], c = s.pts[((p.j + s.m - 1) % s.m) * s.n + p.i]; e.subVectors(b.x, c.x).cross(d.subVectors(p.x, p.up.x)).normalize();   // which way this bit of cloth faces
          const f = e.dot(this.wind); w.copy(this.wind).multiplyScalar(0.25).addScaledVector(e, 1.05 * f); p.v.addScaledVector(w, g * h);
          p.v.lerp(p.r, kin); p.v.addScaledVector(e, -e.dot(p.v) * kflat); p.v.multiplyScalar(kedge); const sp = p.v.length(); if (sp > 5) p.v.multiplyScalar(5 / sp); p.x.addScaledVector(p.v, h);
        }
        for (let it = 0; it < 6; it++) {
          for (const l of links) { d.subVectors(l.b.x, l.a.x); const L = d.length(), x = L - l.d; if (L < 1e-6) continue; const f = 0.5 * x / L * (x > 0 ? l.pull : l.push); l.a.x.addScaledVector(d, f); l.b.x.addScaledVector(d, -f); }
          s.caps.forEach((c, ci) => {
            for (const p of pts) { if (!p.i) continue; const r = this.away(c, p.x, d), m = p.lim[ci]; if (r < m && r > 1e-6) p.x.addScaledVector(d, (m - r) / r); }
            if (it & 1) for (const l of links) { if (!l.ring) continue; e.addVectors(l.a.x, l.b.x).multiplyScalar(0.5); const r = this.away(c, e, d), m = l.lim[ci]; if (r < m && r > 1e-6) { l.a.x.addScaledVector(d, (m - r) / r); l.b.x.addScaledVector(d, (m - r) / r); } }
          });
          for (const p of pts) { // length and largest swing, from the top down
            if (!p.i) continue; d.subVectors(p.x, p.up.x).normalize(); goal.copy(p.off).applyQuaternion(s.q).normalize(); const c = d.dot(goal);
            if (c < cosMax) { e.copy(d).addScaledVector(goal, -c).normalize(); d.copy(goal).multiplyScalar(cosMax).addScaledVector(e, sinMax); }
            p.x.copy(p.up.x).addScaledVector(d, p.len); p.up.seg.copy(q2.setFromUnitVectors(goal, d).multiply(s.q));
          }
        }
        for (const p of pts) if (p.i) p.v.subVectors(p.x, p.o).divideScalar(h);
      }
    }
    for (const s of this.sets) { // back to the bones
      const inv = new THREE.Matrix4().copy(s.p1).invert(); q.copy(s.q).invert(); s.p0.copy(s.p1);
      for (const p of s.pts) { p.b.position.copy(p.x).applyMatrix4(inv); const src = p.last ? p.up.seg : p.seg; p.b.quaternion.copy(q).multiply(src).multiply(p.b.userData.q || (p.b.userData.q = p.q0.clone())); }
    }
  }
}

// Last safeguard, on the graphics card: the legs' real shape (radius by height and direction, measured on the skin once)
// and every cloth point that ends up inside is moved back out to the skin.
const LEGS = [['LeftUpLeg', 'LeftLeg'], ['LeftLeg', 'LeftFoot'], ['RightUpLeg', 'RightLeg'], ['RightLeg', 'RightFoot']], NT = 16, NA = 24, T0 = -0.06, T1 = 1.10;
export class Legs {
  constructor(fig, body, cloth) {
    this.caps = LEGS.map(([a, b]) => { const A = fig.getObjectByName('mixamorig' + a), B = fig.getObjectByName('mixamorig' + b), p = A.getWorldPosition(V()), q = B.getWorldPosition(V()), y = V().subVectors(q, p), len = y.length(); y.normalize();
      const x = new THREE.Vector3(1, 0, 0).addScaledVector(y, -y.x).normalize(), z = V().crossVectors(x, y), m = new THREE.Matrix4().makeBasis(x, y.multiplyScalar(len), z).setPosition(p);
      return { bone: A, m: new THREE.Matrix4().copy(A.matrixWorld).invert().multiply(m), fwd: new THREE.Matrix4(), inv: new THREE.Matrix4() }; });
    this.place(); const v = V(), l = V(), tab = this.tab = new Float32Array(4 * NT * NA);
    const pos = (m, i) => { m.getVertexPosition(i, v); return v.applyMatrix4(m.matrixWorld); };
    for (const m of body) { m.skeleton.update(); for (let i = 0, n = m.geometry.attributes.position.count; i < n; i++) { pos(m, i); this.caps.forEach((c, k) => { l.copy(v).applyMatrix4(c.inv); const r = Math.hypot(l.x, l.z); if (r > 0.15) return;
      const t = (l.y - T0) / (T1 - T0) * (NT - 1), a = (Math.atan2(l.z, l.x) / (2 * Math.PI) + 1) % 1 * NA; if (t < -0.6 || t > NT - 0.4) return; const j = Math.round(Math.min(NT - 1, Math.max(0, t))), u = Math.round(a) % NA, o = k * NT * NA + j * NA + u; if (r > tab[o]) tab[o] = r; }); } }
    for (let pass = 0; pass < NA; pass++) { const old = tab.slice(); for (let o = 0; o < tab.length; o++) if (!old[o]) { const row = o - o % NA, a = old[row + (o + 1) % NA], b = old[row + (o + NA - 1) % NA]; tab[o] = a && b ? (a + b) / 2 : a || b; } }
    this.tex = new THREE.DataTexture(tab, NA, 4 * NT, THREE.RedFormat, THREE.FloatType); this.tex.needsUpdate = true;
    this.cloth = cloth.map(mesh => {
      mesh.skeleton.update(); const n = mesh.geometry.attributes.position.count, keep = new Float32Array(4 * n);
      for (let i = 0; i < n; i++) { pos(mesh, i); this.caps.forEach((c, k) => { l.copy(v).applyMatrix4(c.inv); keep[4 * i + k] = Math.hypot(l.x, l.z) * 0.985; }); }
      mesh.geometry.setAttribute('aKeep', new THREE.BufferAttribute(keep, 4)); const u = { uLegT: { value: this.tex }, uIn: { value: this.caps.map(() => new THREE.Matrix4()) }, uOut: { value: this.caps.map(() => new THREE.Matrix4()) } }, old = mesh.material, mat = mesh.material = old.clone();
      const patch = sh => { Object.assign(sh.uniforms, u); sh.fragmentShader = sh.fragmentShader.replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n roughnessFactor = max(roughnessFactor, .8); // fabric, also on the inside')
        .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\n material.specularF90 = .25;')
        .replace('#include <map_fragment>', '#include <map_fragment>\n { float hi = max(diffuseColor.r, max(diffuseColor.g, diffuseColor.b)), lo = min(diffuseColor.r, min(diffuseColor.g, diffuseColor.b)); diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.040, .007, .006), smoothstep(.55, .30, (hi - lo) / max(hi, 1e-4)) * smoothstep(.035, .08, hi)); } // bare grey patches the first figure left on the insides'); sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\n' + GLSL).replace('#include <skinning_vertex>', '#include <skinning_vertex>\n for (int k = 0; k < 4; k++) transformed = offLeg(transformed, k);'); };
      mat.onBeforeCompile = patch; mat.customProgramCacheKey = () => 'legs'; const dm = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, side: THREE.DoubleSide }); dm.onBeforeCompile = patch; dm.customProgramCacheKey = () => 'legs-depth'; mesh.customDepthMaterial = dm;
      return { mesh, u, keep, inv: new THREE.Matrix4() }; });
  }
  place() { for (const c of this.caps) { c.fwd.multiplyMatrices(c.bone.matrixWorld, c.m); c.inv.copy(c.fwd).invert(); } }
  update() { this.place(); for (const c of this.cloth) { c.inv.copy(c.mesh.matrixWorld).invert(); this.caps.forEach((k, i) => { c.u.uIn.value[i].multiplyMatrices(k.inv, c.mesh.matrixWorld); c.u.uOut.value[i].multiplyMatrices(c.inv, k.fwd); }); } }
  // the same as the shader, for tests
  push(c, i, v) { const l = V(); this.caps.forEach((k, n) => { l.copy(v).applyMatrix4(k.inv); const t = (l.y - T0) / (T1 - T0) * (NT - 1); if (t < 0 || t > NT - 1) return; const r = Math.hypot(l.x, l.z), a = (Math.atan2(l.z, l.x) / (2 * Math.PI) + 1) % 1 * NA, j = Math.min(NT - 2, Math.floor(t)), u = Math.floor(a), f = t - j, g = a - u, T = (jj, uu) => this.tab[n * NT * NA + jj * NA + uu % NA];
    const R = (T(j, u) * (1 - g) + T(j, u + 1) * g) * (1 - f) + (T(j + 1, u) * (1 - g) + T(j + 1, u + 1) * g) * f, m = Math.min(R + 0.005, c.keep[4 * i + n]); if (r < m && r > 1e-5) { l.x *= m / r; l.z *= m / r; v.copy(l).applyMatrix4(k.fwd); } }); return v; }
}
const GLSL = `attribute vec4 aKeep; uniform sampler2D uLegT; uniform mat4 uIn[4]; uniform mat4 uOut[4];
float legR(int k, int j, int a) { return texelFetch(uLegT, ivec2(a % ${NA}, k * ${NT} + j), 0).r; }
vec3 offLeg(vec3 p, int k) {
  vec3 l = (uIn[k] * vec4(p, 1.)).xyz; float t = (l.y - (${T0.toFixed(3)})) * ${((NT - 1) / (T1 - T0)).toFixed(5)}; if (t < 0. || t > ${(NT - 1).toFixed(1)}) return p;
  float r = length(l.xz); if (r > .16 || r < 1e-5) return p; float a = fract(atan(l.z, l.x) / 6.2831853 + 1.) * ${NA.toFixed(1)}; int j = min(${NT - 2}, int(t)), u = int(a); float f = t - float(j), g = a - float(u);
  float R = mix(mix(legR(k, j, u), legR(k, j, u + 1), g), mix(legR(k, j + 1, u), legR(k, j + 1, u + 1), g), f), m = min(R + .005, aKeep[k]);
  if (r < m) { l.xz *= m / r; return (uOut[k] * vec4(l, 1.)).xyz; } return p; }
`;
