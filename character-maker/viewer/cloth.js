// Loose cloth on any figure: a net of points (bones C_0, C_1, … in the model) that hangs from the body and swings.
// It works in the figure's own frame. Turning the view counts as turning the figure, so the cloth lags and then catches up.
import * as THREE from 'three';
const V = () => new THREE.Vector3(), DEPTH = [0, .07, .15, .26, .4, .6, 1], W = [15, 12, 9, 6.4, 5, 4.2, 3.7];   // how fast a point returns to the way it hangs (1/s), by its distance from the seam (m)
const INNER = 2.1, FLAT = 4, EDGE = .7, SWING = 58 * Math.PI / 180, MARGIN = .02;
const pull = g => { let i = 0; while (i < DEPTH.length - 2 && g > DEPTH[i + 1]) i++; const t = Math.min(1, (g - DEPTH[i]) / (DEPTH[i + 1] - DEPTH[i])); return W[i] + (W[i + 1] - W[i]) * t; };

export const HOME = { pull: .3, push: .06 };   // a little of every point's pull goes to its own place, or a long cloak wanders off row by row; how much links resist being pushed together
export class Cloth {
  constructor(fig, net) {
    const bone = n => fig.getObjectByName('mixamorig' + n); this.t = 0; this.wind = V(); this.gust = 0; this.first = true; fig.updateMatrixWorld(true);
    const roots = new Map(); this.roots = [];
    const frame = n => { if (!roots.has(n)) { const o = bone(n), r = { o, inv0: new THREE.Matrix4().copy(o.matrixWorld).invert(), m: new THREE.Matrix4(), q: new THREE.Quaternion(), q0: o.getWorldQuaternion(new THREE.Quaternion()).invert() }; roots.set(n, r); this.roots.push(r); } return roots.get(n); };
    this.pts = net.points.map((p, i) => ({ i, b: fig.getObjectByName('C_' + i), x0: new THREE.Vector3(...p), x: new THREE.Vector3(...p), o: V(), v: V(), a: V(), z: V(), rest: V(), r: V(), seg: new THREE.Quaternion(), frame: frame(net.bone[i]), depth: net.depth[i], lim: [], near: [] }));
    for (const p of this.pts) { const u = net.up[p.i]; p.up = u < 0 ? null : this.pts[u]; if (p.up) { p.off = p.x0.clone().sub(p.up.x0); p.len = p.off.length(); p.w = pull(p.depth) * (net.stiff[p.i] || 1); } }
    this.links = net.links.map(([a, b]) => ({ a: this.pts[a], b: this.pts[b] })); for (const l of this.links) { l.d = l.a.x0.distanceTo(l.b.x0); l.a.near.push(l.b); l.b.near.push(l.a); l.held = l.a.up === l.b || l.b.up === l.a; }
    // the two neighbours that, with the piece above, show best which way the cloth faces here
    for (const p of this.pts) { if (!p.up) continue; let best = -1; const d = p.off.clone().normalize(), e = V(), all = [...p.near, ...p.up.near].filter(q => q !== p && q !== p.up); p.b1 = p.up; p.b2 = p; for (const a of all) for (const b of all) if (a.i < b.i) { const s = e.subVectors(a.x0, b.x0).cross(d).length() / (1 + 2 * Math.abs(a.x0.distanceTo(p.x0) - b.x0.distanceTo(p.x0))); if (s > best) { best = s; p.b1 = a; p.b2 = b; } } }
    this.order = this.pts.filter(p => p.up).sort((a, b) => a.depth - b.depth); this.fixed = this.pts.filter(p => !p.up);
    this.caps = net.caps.map(([a, b, r]) => ({ a: bone(a), b: bone(b), r, p: V(), q: V(), dir: V(), l2: 1 })); this.place(); const d = V(); for (const p of this.pts) p.lim = this.caps.map(c => Math.min(c.r + MARGIN, this.away(c, p.x0, d) * .985));
    for (const l of this.links) { d.addVectors(l.a.x0, l.b.x0).multiplyScalar(.5); const m = d.clone(); l.lim = this.caps.map(c => Math.min(c.r + MARGIN, this.away(c, m, d) * .985)); }
    for (const r of this.roots) r.m0 = new THREE.Matrix4(); this.axis = V().setFromMatrixPosition(bone('Hips').matrixWorld);
  }
  place() { for (const c of this.caps) { c.p.setFromMatrixPosition(c.a.matrixWorld); c.q.setFromMatrixPosition(c.b.matrixWorld); c.dir.subVectors(c.q, c.p); c.l2 = c.dir.lengthSq() || 1e-9; } }
  away(c, x, d) { d.subVectors(x, c.p); const t = Math.min(1, Math.max(0, d.dot(c.dir) / c.l2)); d.addScaledVector(c.dir, -t); return d.length(); }
  reset() { this.first = true; }
  step(dt, yaw = 0) {
    if (dt <= 0 || !this.pts.length) return; const n = Math.max(1, Math.ceil(dt * 120)), h = dt / n, top = 7 * h, d = V(), e = V(), w = V(), goal = V(), q = new THREE.Quaternion(), cosM = Math.cos(SWING), sinM = Math.sin(SWING); this.place();
    for (const r of this.roots) { r.m.multiplyMatrices(r.o.matrixWorld, r.inv0); r.o.getWorldQuaternion(r.q).multiply(r.q0); }
    for (const p of this.pts) { p.z.copy(p.x0).applyMatrix4(p.frame.m); if (this.first) { p.a.copy(p.z); p.x.copy(p.z); p.v.set(0, 0, 0); } p.seg.copy(p.frame.q); } this.first = false; for (const l of this.links) l.e = Math.min(1.3 * l.d, Math.max(l.d, l.a.z.distanceTo(l.b.z)));   // the pose itself never strains the cloth
    const spin = Math.max(-top, Math.min(top, yaw / n)), cs = Math.cos(spin), sn = Math.sin(spin), ax = this.axis.x, az = this.axis.z, kin = 1 - Math.exp(-INNER * h), kflat = 1 - Math.exp(-FLAT * h), kedge = Math.exp(-EDGE * h);
    for (let k = 1; k <= n; k++) {
      this.t += h; const t = this.t; for (const p of this.fixed) { p.x.lerpVectors(p.a, p.z, k / n); p.o.copy(p.x); }
      for (const p of this.order) {
        const X = p.x; p.r.set(0, 0, 0);
        if (spin) { const x = X.x - ax, z = X.z - az, vx = p.v.x, vz = p.v.z, ox = X.x, oz = X.z; X.x = ax + x * cs + z * sn; X.z = az - x * sn + z * cs; p.v.x = vx * cs + vz * sn; p.v.z = -vx * sn + vz * cs; p.r.set((ox - X.x) / h, 0, (oz - X.z) / h); }
        p.o.copy(X); q.copy(p.frame.q).slerp(p.up.seg, p.up.up ? .55 : 0); goal.copy(p.off).applyQuaternion(q).add(p.up.x).lerp(p.z, HOME.pull); p.v.addScaledVector(d.subVectors(goal, X), p.w * p.w * h);
        const ph = this.wind.x * X.x + this.wind.z * X.z, g = this.gust * Math.min(1, .2 + p.depth * 1.6) * Math.max(.05, .66 + .34 * Math.sin(.8 * t - 1.6 * ph) + .26 * Math.sin(2.3 * t + 1.7 - 9 * ph + 5 * X.y));
        e.subVectors(p.b1.x, p.b2.x).cross(d.subVectors(X, p.up.x)); const el = e.length(); el > 1e-7 ? e.multiplyScalar(1 / el) : e.set(0, 0, 0);
        w.copy(this.wind).multiplyScalar(.25).addScaledVector(e, 1.05 * e.dot(this.wind)); p.v.addScaledVector(w, g * h); p.v.lerp(p.r, kin); p.v.addScaledVector(e, -e.dot(d.subVectors(p.v, p.r)) * kflat); p.v.multiplyScalar(kedge); const sp = p.v.length(); if (sp > 5) p.v.multiplyScalar(5 / sp); X.addScaledVector(p.v, h);
      }
      for (let it = 0; it < 5; it++) {
        for (const l of this.links) { d.subVectors(l.b.x, l.a.x); const len = d.length(), x = len - (len < l.d ? l.d : Math.min(len, l.e)); if (len < 1e-6) continue; const f = x / len * (x > 0 ? 1 : l.held ? .6 : HOME.push), A = l.a.up, B = l.b.up; if (A && B) { l.a.x.addScaledVector(d, .5 * f); l.b.x.addScaledVector(d, -.5 * f); } else if (A) l.a.x.addScaledVector(d, f * .8); else if (B) l.b.x.addScaledVector(d, -f * .8); }
        this.caps.forEach((c, ci) => { for (const p of this.order) { const r = this.away(c, p.x, d), m = p.lim[ci]; if (r < m && r > 1e-6) p.x.addScaledVector(d, (m - r) / r); }
          if (it & 1) for (const l of this.links) { e.addVectors(l.a.x, l.b.x).multiplyScalar(.5); const r = this.away(c, e, d), m = l.lim[ci]; if (r < m && r > 1e-6) { if (l.a.up) l.a.x.addScaledVector(d, (m - r) / r); if (l.b.up) l.b.x.addScaledVector(d, (m - r) / r); } } });
        for (const p of this.order) { // only the limits: too long, too short, swung too far. Setting every length here moved just one end of each pair, which fed the cloth energy
          d.subVectors(p.x, p.up.x); const len = d.length() || 1e-6, lo = .8 * p.len, hi = 1.05 * p.len; d.multiplyScalar(1 / len); let fix = len < lo ? lo : len > hi ? hi : 0; goal.copy(p.off).applyQuaternion(p.frame.q).normalize(); const c = d.dot(goal); if (c < cosM) { e.copy(d).addScaledVector(goal, -c).normalize(); d.copy(goal).multiplyScalar(cosM).addScaledVector(e, sinM); fix = fix || len; }
          if (fix) p.x.copy(p.up.x).addScaledVector(d, fix); p.seg.setFromUnitVectors(goal, d).multiply(p.frame.q); }
      }
      for (const p of this.order) p.v.subVectors(p.x, p.o).divideScalar(h);
    }
    for (const p of this.pts) { p.a.copy(p.z); p.b.position.copy(p.x); q.copy(p.seg); let m = 1; for (const o of p.near) if (o.up === p) q.slerp(o.seg, 1 / ++m); p.b.quaternion.copy(q); }   // a point turns with the pieces above and below it
  }
}
