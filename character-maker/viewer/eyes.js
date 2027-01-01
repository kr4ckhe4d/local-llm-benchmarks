// The eyes: small patches on the face (eyes.json, from eyeset.py), drawn sharp at any distance. They blink and glance about.
import * as THREE from 'three';
const N = 48;
export class Eyes {
  constructor(fig, list, head) {
    let sk = null; fig.traverse(o => { if (o.isSkinnedMesh && !sk && o.skeleton.bones.some(b => /Head$/.test(b.name))) sk = o.skeleton; });
    const i = sk.bones.findIndex(b => /Head$/.test(b.name)), bone = sk.bones[i], inv = new THREE.Matrix4().fromArray(head);   // from the rig: the shrunk model keeps its own units
    this.u = { blink: { value: 0 }, gaze: { value: new THREE.Vector2() } }; this.t = 0; this.next = 1.6; this.look = 1; this.to = new THREE.Vector2(); this.meshes = [];
    for (const e of list) {
      const g = new THREE.BufferGeometry(), n = e.n, ix = []; g.setAttribute('position', new THREE.Float32BufferAttribute(e.pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(e.uv, 2));
      for (let y = 0; y < n - 1; y++) for (let x = 0; x < n - 1; x++) { const a = y * n + x; ix.push(a, a + n, a + 1, a + 1, a + n, a + n + 1); }
      g.setIndex(ix); g.applyMatrix4(inv); g.computeVertexNormals();
      const d = new Float32Array(N * 2); for (let k = 0; k < N; k++) { d[k * 2] = e.upper[k]; d[k * 2 + 1] = e.lower[k]; }
      const lids = new THREE.DataTexture(d, N, 1, THREE.RGFormat, THREE.FloatType); lids.needsUpdate = true;   // read with texelFetch: float textures don't blend on every phone
      const m = new THREE.MeshStandardMaterial({ roughness: 0.32, envMapIntensity: 0.35, metalness: 0, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4, side: THREE.DoubleSide });
      m.defines = { USE_UV: '' }; const V = c => new THREE.Vector3(...c), un = { ...this.u, lids: { value: lids }, wid: { value: e.width }, iris: { value: new THREE.Vector3(...e.iris, e.radius) }, irisC: { value: V(e.colour) }, whiteC: { value: V(e.white) }, lidC: { value: new THREE.Vector4(...e.lid) } };
      m.onBeforeCompile = s => {
        Object.assign(s.uniforms, un);
        s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
uniform sampler2D lids; uniform float wid, blink; uniform vec2 gaze; uniform vec3 iris, irisC, whiteC; uniform vec4 lidC;
vec2 lidAt(float x) { float t = clamp(x / wid + .5, 0., 1.) * ${N - 1}.; int i = int(min(floor(t), ${N - 2}.)); return mix(texelFetch(lids, ivec2(i, 0), 0).rg, texelFetch(lids, ivec2(i + 1, 0), 0).rg, t - float(i)); }
float h1(float n) { return fract(sin(n * 91.7) * 4375.3); } float no(float x) { float i = floor(x), f = fract(x); return mix(h1(i), h1(i + 1.), f * f * (3. - 2. * f)); }`)
          .replace('#include <map_fragment>', `vec2 p = vUv; vec2 L = lidAt(p.x); float px = max(fwidth(p.x), fwidth(p.y)) + 1e-6, top = L.x, bot = L.y, edge = mix(top, bot, blink), inX = smoothstep(0., px * 1.5, wid * .5 - abs(p.x));
float hgt = max(top - bot, 1e-5), open = smoothstep(-px, px, top + wid * .012 - p.y) * smoothstep(-px, px, p.y - bot + wid * .008) * inX;
float shut = smoothstep(-px, px, p.y - edge);
vec2 q = (p - iris.xy - gaze * iris.z) / iris.z; float r = length(q), a = atan(q.y, q.x), aa = px / iris.z;
float fib = no(a * 9. + 40.) * .5 + no(a * 23. + 90.) * .35 + no(r * 7. + a * 5. + 20.) * .15;
vec3 ir = irisC * (.45 + 1.1 * fib) * mix(1.3, .7, smoothstep(.35, .95, r)) * (1. + .7 * smoothstep(.2, -.9, q.y)); ir *= 1. - .82 * smoothstep(.76, 1., r);
ir = mix(vec3(.004), ir, smoothstep(.40 - aa, .44 + aa, r));
float cor = abs(p.x) / (wid * .5); vec3 wh = mix(whiteC, whiteC * vec3(.86, .56, .5), smoothstep(.72, 1., cor)) * (1. - .22 * cor * cor);
vec3 ey = mix(ir, wh, smoothstep(.97 - aa, 1.03 + aa, r));
ey *= mix(.3, 1., smoothstep(0., .34, (edge - p.y) / hgt)) * mix(.72, 1., smoothstep(0., .14, (p.y - bot) / hgt));           // the lids' shadow
vec2 g1 = (q - gaze * -.6 - vec2(-.34, .36)) / .2, g2 = (q - gaze * -.6 - vec2(.34, -.4)) / .11; float gl = exp(-pow(dot(g1, g1), 2.)) + .4 * exp(-dot(g2, g2)); gl *= 1. - shut;
float line = exp(-pow((p.y - edge) / (wid * .022), 2.)) * smoothstep(1., .86, cor), low = exp(-pow((p.y - bot) / (wid * .014), 2.)) * smoothstep(1., .8, cor);
vec3 c = ey * (1. - .8 * line) * (1. - .35 * low);
float lash = smoothstep(wid * .05, 0., p.y - top) * step(top, p.y) * inX * smoothstep(1., .8, cor) * .6; diffuseColor.rgb = mix(vec3(.02, .012, .008), c, open); diffuseColor.a = max(open * (1. - shut), max(lash * (1. - .6 * blink), open * line * .8 * smoothstep(0., .3, blink))); diffuseColor.rgb = mix(diffuseColor.rgb, mix(lidC.rgb, vec3(.02, .012, .008), lidC.w > .5 ? line * .8 : 1.), shut); if (lidC.w > .5) diffuseColor.a = max(open, lash);   // no skin was painted under this eye: the lid brings its own
if (diffuseColor.a < .01) discard;`)
          .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = mix(.5, .75, shut);')
          .replace('#include <normal_fragment_maps>', `vec3 dx = dFdx(-vViewPosition), dy = dFdy(-vViewPosition); vec2 ux = dFdx(vUv), uy = dFdy(vUv); float dt2 = ux.x * uy.y - ux.y * uy.x; if (abs(dt2) > 1e-14) { vec3 T = (dx * uy.y - dy * ux.y) / dt2, B = (dy * ux.x - dx * uy.x) / dt2; normal = normalize(normal + (normalize(T) * p.x / wid + normalize(B) * p.y / wid) * 1.1 * (1. - shut)); }`)
          .replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance += vec3(gl * .9);');
      };
      const o = new THREE.Mesh(g, m); o.renderOrder = 2; o.receiveShadow = true; o.frustumCulled = false; bone.add(o); this.meshes.push(o);
    }
  }
  step(dt, alive) {
    if (!alive) { this.u.blink.value = 0; return; }
    this.t += dt; const b = (this.t - this.next) / 0.17; if (b > 1) this.next = this.t + (Math.random() < .15 ? .12 : 1.8 + Math.random() * 3.6);
    this.u.blink.value = b > 0 && b < 1 ? Math.sin(Math.PI * Math.min(1, b)) ** .7 : 0;
    if (this.t > this.look) { this.look = this.t + .7 + Math.random() * 2.6; const k = Math.random(); this.to.set((Math.random() - .5) * (k < .4 ? .1 : .6), (Math.random() - .5) * (k < .4 ? .06 : .18)); }
    this.u.gaze.value.lerp(this.to, 1 - Math.exp(-dt * 26));
  }
}
