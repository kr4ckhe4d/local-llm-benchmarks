// The hair: a few thousand separate strands. 140 guide strands are simulated one by one; every drawn strand follows the
// two or three guides nearest its root, with its own wave, length and thickness. hair.bin holds the roots, the guides at
// rest and two distance grids (shoulders and armour, head and mask) that the guides collide with.
import * as THREE from 'three';
const ZUP = new THREE.Matrix4().set(1, 0, 0, 0, 0, 0, -1, 0, 0, 1, 0, 0, 0, 0, 0, 1);   // the grids are in Blender's axes
const SPRING = [30, 17, 11, 8.5, 7.2, 6.4, 5.8, 5.4, 5], INNER = 5.2, AIR = 2.4, SEG = 18;

export class Hair {
  constructor(fig, buf, scene, small) {
    const jl = new Uint32Array(buf, 0, 1)[0], M = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, jl))), at = k => { const [o, n, t] = M.parts[k]; return t === 'i1' ? new Int8Array(buf, 4 + jl + o, n) : new Float32Array(buf, 4 + jl + o, n); };
    const bone = n => fig.getObjectByName('mixamorig' + n); this.head = bone('Head'); this.chest = bone('Spine2'); this.axis = new THREE.Vector3().setFromMatrixPosition(bone('Hips').matrixWorld);
    const G = this.ng = M.ng, P = this.np = M.np, rest = at('guide'), inv = new THREE.Matrix4().copy(this.head.matrixWorld).invert(), v = new THREE.Vector3(), q = new THREE.Quaternion(), s = new THREE.Vector3();
    this.grids = [['torso', this.chest], ['head', this.head]].map(([k, b]) => ({ b, f: at(k), ...M.grids[k], m0: new THREE.Matrix4().multiplyMatrices(ZUP, b.matrixWorld), e: new Float32Array(12), back: new Float32Array(9), m: new THREE.Matrix4() }));
    this.x = new Float32Array(rest); this.v = new Float32Array(G * P * 3); this.o = new Float32Array(G * P * 3); this.local = new Float32Array(G * 3); this.a = new Float32Array(G * 3); this.z = new Float32Array(G * 3);
    this.dir = new Float32Array(G * P * 3); this.len = new Float32Array(G * P); this.stiff = new Float32Array(G); this.ph = new Float32Array(G); this.lim = new Float32Array(G * P * 2); this.first = true; this.t = 0;
    const rnd = k => { const r = Math.sin(k * 127.1 + 311.7) * 43758.5453; return r - Math.floor(r); }; this.hq0 = new THREE.Quaternion(); this.head.matrixWorld.decompose(v, this.hq0, s); q.copy(this.hq0).invert();
    for (let g = 0; g < G; g++) { this.stiff[g] = 0.85 + 0.35 * rnd(g); this.ph[g] = 6.283 * rnd(g + 500);
      for (let i = 0; i < P; i++) { const k = 3 * (g * P + i); if (!i) { v.fromArray(rest, k).applyMatrix4(inv).toArray(this.local, 3 * g); continue; }
        v.set(rest[k] - rest[k - 3], rest[k + 1] - rest[k - 2], rest[k + 2] - rest[k - 1]); this.len[g * P + i] = v.length(); v.normalize().applyQuaternion(q).toArray(this.dir, k); } }
    this.frames(); for (let c = 0; c < 2; c++) for (let n = 0; n < G * P; n++) this.lim[2 * n + c] = Math.min(0.012 + 0.016 * rnd(Math.floor(n / P) + 90), this.dist(this.grids[c], rest[3 * n], rest[3 * n + 1], rest[3 * n + 2]) * 0.96);
    // ---- what is drawn
    this.data = new Float32Array(G * P * 4); this.tex = new THREE.DataTexture(this.data, P, G, THREE.RGBAFormat, THREE.FloatType); const ns = small ? Math.floor(M.ns * 0.55) : M.ns, geo = this.geo = new THREE.InstancedBufferGeometry(); geo.instanceCount = ns;
    const a = [], ix = []; for (let i = 0; i <= SEG; i++) { a.push(i / SEG, -1, 0, i / SEG, 1, 0); if (i < SEG) { const b = 2 * i; ix.push(b, b + 2, b + 1, b + 1, b + 2, b + 3); } }
    geo.setAttribute('position', new THREE.Float32BufferAttribute(a, 3)); geo.setAttribute('normal', new THREE.Float32BufferAttribute(new Float32Array(a.length).fill(0.577), 3)); geo.setIndex(ix);
    const inst = (n, arr) => geo.setAttribute(n, new THREE.InstancedBufferAttribute(arr.slice(0, ns * 3), 3)); inst('iG', at('strandG')); inst('iW', at('strandW')); inst('iO', at('strandO'));
    const R = new Float32Array(ns * 4); for (let i = 0; i < ns; i++) { R[4 * i] = 0.72 + 0.28 * Math.sqrt(rnd(i + 0.5)); R[4 * i + 1] = rnd(i + 7000.5); R[4 * i + 2] = (small ? 0.00135 : 0.00095) * (0.7 + 0.7 * rnd(i + 20000.5)); R[4 * i + 3] = rnd(i + 31000.5); } geo.setAttribute('iR', new THREE.InstancedBufferAttribute(R, 4));
    const u = this.u = { uG: { value: this.tex }, uHead: { value: new THREE.Matrix3() }, uPx: { value: 0.001 }, uTint: { value: new THREE.Vector3(...M.tint) } }, mat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.42, metalness: 0, envMapIntensity: 0.8, side: THREE.DoubleSide });
    const patch = depth => sh => { Object.assign(sh.uniforms, u); let c = sh.vertexShader.replace('#include <common>', '#include <common>\n' + GLSL(P)).replace('#include <begin_vertex>', depth ? 'strand(); vec3 transformed = hP;' : 'vec3 transformed = hP;');
      if (!depth) { c = c.replace('#include <beginnormal_vertex>', 'strand(); vec3 objectNormal = hN;').replace('#include <defaultnormal_vertex>', 'vec3 transformedNormal = normalize(mat3(viewMatrix) * hN);'); sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vTint;').replace('#include <color_fragment>', 'diffuseColor.rgb = vTint;').replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\n material.specularF90 = .12; material.specularColor *= .7;').replace('#include <normal_fragment_begin>', 'vec3 normal = normalize(vNormal); vec3 nonPerturbedNormal = normal;'); }
      sh.vertexShader = c; };
    mat.onBeforeCompile = patch(false); mat.customProgramCacheKey = () => 'hair'; const dm = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, side: THREE.DoubleSide }); dm.onBeforeCompile = patch(true); dm.customProgramCacheKey = () => 'hair-depth';
    this.mesh = new THREE.Mesh(geo, mat); this.mesh.customDepthMaterial = dm; this.mesh.frustumCulled = false; this.mesh.castShadow = this.mesh.receiveShadow = true; this.mesh.name = 'Strands'; scene.add(this.mesh); this.show();
  }
  frames() { for (const g of this.grids) { const m = g.m.copy(g.b.matrixWorld).invert().premultiply(g.m0).elements, e = g.e; for (let r = 0; r < 3; r++) for (let c = 0; c < 4; c++) e[4 * r + c] = m[4 * c + r]; } }
  // distance to the surface in metres (negative inside); the way out is left in this.nx, ny, nz
  dist(g, x, y, z) {
    const e = g.e, n = g.n, F = g.f, a = (e[0] * x + e[1] * y + e[2] * z + e[3] - g.lo[0]) / g.h, b = (e[4] * x + e[5] * y + e[6] * z + e[7] - g.lo[1]) / g.h, c = (e[8] * x + e[9] * y + e[10] * z + e[11] - g.lo[2]) / g.h;
    if (!(a > 0 && b > 0 && c > 0 && a < n[0] - 1.001 && b < n[1] - 1.001 && c < n[2] - 1.001)) return 1;
    const i = a | 0, j = b | 0, k = c | 0, p = a - i, q = b - j, r = c - k, sy = n[2], sx = n[1] * n[2], o = i * sx + j * sy + k;
    const c000 = F[o], c001 = F[o + 1], c010 = F[o + sy], c011 = F[o + sy + 1], c100 = F[o + sx], c101 = F[o + sx + 1], c110 = F[o + sx + sy], c111 = F[o + sx + sy + 1];
    const u00 = c000 + (c001 - c000) * r, u01 = c010 + (c011 - c010) * r, u10 = c100 + (c101 - c100) * r, u11 = c110 + (c111 - c110) * r, v0 = u00 + (u01 - u00) * q, v1 = u10 + (u11 - u10) * q;
    const gx = v1 - v0, gy = (u01 - u00) * (1 - p) + (u11 - u10) * p, gz = ((c001 - c000) * (1 - q) + (c011 - c010) * q) * (1 - p) + ((c101 - c100) * (1 - q) + (c111 - c110) * q) * p, l = Math.hypot(gx, gy, gz) || 1;
    this.nx = (e[0] * gx + e[4] * gy + e[8] * gz) / l; this.ny = (e[1] * gx + e[5] * gy + e[9] * gz) / l; this.nz = (e[2] * gx + e[6] * gy + e[10] * gz) / l; return (v0 + (v1 - v0) * p) / 1000;
  }
  reset() { this.first = true; }
  step(dt, yaw, wind, gust) {
    if (dt <= 0) return; const G = this.ng, P = this.np, { x, v, o, a, z, local, dir, len } = this, n = Math.max(1, Math.ceil(dt * 120)), h = dt / n, m = this.head.matrixWorld.elements, R = m, top = 7 * h;
    this.frames();
    for (let g = 0; g < G; g++) { const k = 3 * g, X = local[k], Y = local[k + 1], Z = local[k + 2]; z[k] = m[0] * X + m[4] * Y + m[8] * Z + m[12]; z[k + 1] = m[1] * X + m[5] * Y + m[9] * Z + m[13]; z[k + 2] = m[2] * X + m[6] * Y + m[10] * Z + m[14]; }
    if (this.first) { a.set(z); v.fill(0); for (let g = 0; g < G; g++) for (let i = 0; i < P; i++) { const k = 3 * (g * P + i), L = len[g * P + i]; for (let c = 0; c < 3; c++) x[k + c] = i ? x[k + c - 3] + L * (R[c] * dir[k] + R[4 + c] * dir[k + 1] + R[8 + c] * dir[k + 2]) : z[3 * g + c]; } this.first = false; }
    const spin = Math.max(-top, Math.min(top, yaw / n)), cs = Math.cos(spin), sn = Math.sin(spin), ax = this.axis.x, az = this.axis.z, kin = 1 - Math.exp(-INNER * h), kair = Math.exp(-AIR * h);
    for (let s = 1; s <= n; s++) {
      this.t += h; const t = this.t, f = s / n;
      for (let g = 0; g < G; g++) {
        const r = 3 * g * P, st = this.stiff[g], ph = this.ph[g]; for (let c = 0; c < 3; c++) o[r + c] = x[r + c] = a[3 * g + c] + (z[3 * g + c] - a[3 * g + c]) * f;
        const w = gust * (0.66 + 0.34 * Math.sin(0.9 * t + ph * 0.5) + 0.24 * Math.sin(2.1 * t + 1.9 * ph)), lift = 0.30 * gust * Math.sin(1.4 * t + ph);
        for (let i = 1; i < P; i++) {
          const k = r + 3 * i, L = len[g * P + i], W = (SPRING[i - 1] * st) ** 2 * h; let X = x[k], Y = x[k + 1], Z = x[k + 2], vx = v[k], vy = v[k + 1], vz = v[k + 2], rx = 0, rz = 0;
          if (spin) { const p = X - ax, q = Z - az, X2 = ax + p * cs + q * sn, Z2 = az - p * sn + q * cs, u = vx; rx = (X - X2) / h; rz = (Z - Z2) / h; X = X2; Z = Z2; vx = u * cs + vz * sn; vz = -u * sn + vz * cs; }
          o[k] = X; o[k + 1] = Y; o[k + 2] = Z; const dx = dir[k], dy = dir[k + 1], dz = dir[k + 2];
          vx += W * (x[k - 3] + L * (R[0] * dx + R[4] * dy + R[8] * dz) - X); vy += W * (x[k - 2] + L * (R[1] * dx + R[5] * dy + R[9] * dz) - Y); vz += W * (x[k - 1] + L * (R[2] * dx + R[6] * dy + R[10] * dz) - Z);
          const e = (0.35 + 0.65 * i / (P - 1)) * h; vx += wind.x * w * e; vz += wind.z * w * e; vy += lift * e;
          vx = (vx + (rx - vx) * kin) * kair; vy = vy * (1 - kin) * kair; vz = (vz + (rz - vz) * kin) * kair; const sp = Math.hypot(vx, vy, vz); if (sp > 5) { vx *= 5 / sp; vy *= 5 / sp; vz *= 5 / sp; }
          x[k] = X + vx * h; x[k + 1] = Y + vy * h; x[k + 2] = Z + vz * h;
        }
        for (let it = 0; it < 2; it++) for (let i = 1; i < P; i++) {
          const k = r + 3 * i, nn = g * P + i, L = len[nn];
          for (let c = 0; c < 2; c++) { const d = this.dist(this.grids[c], x[k], x[k + 1], x[k + 2]), m = this.lim[2 * nn + c] - d; if (m > 0) { const q = Math.min(m, 0.03); x[k] += this.nx * q; x[k + 1] += this.ny * q; x[k + 2] += this.nz * q; } }
          const dx = x[k] - x[k - 3], dy = x[k + 1] - x[k - 2], dz = x[k + 2] - x[k - 1], q = L / (Math.hypot(dx, dy, dz) || 1e-6); x[k] = x[k - 3] + dx * q; x[k + 1] = x[k - 2] + dy * q; x[k + 2] = x[k - 1] + dz * q;
        }
        for (let k = r + 3; k < r + 3 * P; k++) v[k] = (x[k] - o[k]) / h;
      }
    }
    a.set(z); this.show();
  }
  show() { const d = this.data, x = this.x; for (let i = 0, n = this.ng * this.np; i < n; i++) { d[4 * i] = x[3 * i]; d[4 * i + 1] = x[3 * i + 1]; d[4 * i + 2] = x[3 * i + 2]; } this.tex.needsUpdate = true; this.u.uHead.value.setFromMatrix4(this.head.matrixWorld).multiply(this.r0 || (this.r0 = new THREE.Matrix3().setFromMatrix4(this.head.matrixWorld).invert())); }
  // size of one pixel at a distance of one metre, so that thin strands never fall between pixels
  pixel(camera, height) { this.u.uPx.value = 2 * Math.tan(camera.fov * Math.PI / 360) / height; }
}
const GLSL = P => `
attribute vec3 iG, iW, iO; attribute vec4 iR; uniform sampler2D uG; uniform mat3 uHead; uniform float uPx; uniform vec3 uTint; varying vec3 vTint; vec3 hP, hN;
vec3 gp(int g, int i) { return texelFetch(uG, ivec2(i, g), 0).xyz; }
void curve(int g, int i, float u, float w, inout vec3 p, inout vec3 d) {
  vec3 b = gp(g, i), c = gp(g, i + 1), a = i > 0 ? gp(g, i - 1) : 2. * b - c, e = i < ${P - 2} ? gp(g, i + 2) : 2. * c - b;
  p += w * .5 * (2. * b + (c - a) * u + (2. * a - 5. * b + 4. * c - e) * u * u + (3. * b - a - 3. * c + e) * u * u * u);
  d += w * .5 * ((c - a) + 2. * (2. * a - 5. * b + 4. * c - e) * u + 3. * (3. * b - a - 3. * c + e) * u * u); }
void strand() {
  float t = position.x, f = t * iR.x * ${(P - 1).toFixed(1)}; int i = min(int(f), ${P - 2}); float u = f - float(i); vec3 p = vec3(0.), d = vec3(0.);
  curve(int(iG.x), i, u, iW.x, p, d); if (iW.y > 0.) curve(int(iG.y), i, u, iW.y, p, d); if (iW.z > 0.) curve(int(iG.z), i, u, iW.z, p, d);
  vec3 T = normalize(d), A = normalize(cross(T, vec3(.31, .11, .94))), B = cross(T, A); float r1 = iR.y, r2 = fract(iR.y * 17.31 + iR.w), r3 = fract(iR.w * 29.7 + iR.y * 3.1), q = smoothstep(0., .35, t), lk = fract(sin(iG.x * 12.9898) * 43758.5453), ph = 6.2831 * r1;
  float wv = 6.2831 * t * (2.1 + 1.3 * floor(r3 * 3.)) + 6.2831 * iG.x * .37 + r2 * 1.6, am = q * (.0026 + .0042 * r2);
  p += uHead * iO * (1. - (.15 + .70 * lk) * t) + q * (.006 + .012 * lk) * (A * sin(5.2 * t + 2.4 * iG.x) + B * cos(4.1 * t + 1.7 * iG.x)) + am * (A * sin(wv) + B * cos(wv * .83)) + t * t * (.004 + .026 * r3 * r3 * r3) * (A * sin(ph) + B * cos(ph)) + q * .0045 * (r2 - .5) * B;
  vec3 mv = (viewMatrix * vec4(p, 1.)).xyz, Tv = normalize(mat3(viewMatrix) * T), E = isOrthographic ? vec3(0., 0., 1.) : normalize(-mv), S = cross(Tv, E); float sl = length(S); S = sl > .05 ? S / sl : vec3(1., 0., 0.);
  float w = iR.z * (1. - .72 * t * t) * (.55 + .45 * smoothstep(0., .08, t)), px = isOrthographic ? 0. : uPx * length(mv) * .42; w = max(w, px);
  mat3 back = transpose(mat3(viewMatrix)); vec3 Sw = back * S; hP = p + Sw * w * position.y; vec3 N = back * cross(S, Tv); if (dot(back * E, N) < 0.) N = -N; hN = normalize(N * .62 + Sw * position.y * .78);
  vec3 c = mix(uTint, uTint * .42, step(.55, iR.w)); c = mix(c, uTint * 1.9 + .006, step(.92, r3)); vTint = c * (.7 + .6 * r1) * mix(.22, 1.2, smoothstep(.0, .6, t));
}
`;
