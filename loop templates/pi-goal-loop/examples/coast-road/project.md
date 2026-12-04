# Project: hill drive to the lighthouse

## Goal

A single web page (`index.html`, ES modules in `src/`, Three.js r187 vendored) showing **a car driving on a
winding country road through a beautiful hilly landscape**, with trees everywhere and **a lighthouse on a
sea headland in the distance**. It should feel like a calm, cinematic drive: rolling green hills, a road
that follows the terrain, forests and lone trees, haze in the valleys, and the lighthouse always somewhere
on the horizon, its beam sweeping at dusk and night. Stylised-realistic, not low-poly: smooth terrain,
textured surfaces, soft lighting.

Real-time and smooth: the car drives the route by itself in an endless loop, the camera follows it, and a
controls panel changes time of day, speed and camera. 60 fps on the dev machine.

"Finished" means every element below is present, every acceptance check passes, and every rubric line
scores >= 4 when you look at the screenshots.

## Scene contents (all required)

| Element | What "good" means |
|---|---|
| Hilly terrain | One large procedural heightfield (at least 3 km x 3 km), rolling hills and valleys from layered noise, no visible grid faceting near the camera (enough resolution or normal-mapped detail), blended materials by slope and height: grass, darker meadow, dirt, rock on steep slopes. Distant hills fade into aerial-perspective haze. |
| Winding road | A closed loop of at least 2.5 km built from a spline (CatmullRomCurve3 or similar) that follows the terrain with cuts and gentle embankments so it never floats or sinks. Asphalt texture, white edge lines and a dashed centre line, gravel/grass verges, gentle banking in curves. The terrain under the road is flattened to meet it; no z-fighting. |
| Car | A recognisable car (procedural geometry or a CC0 glTF under 5 MB): curved body with paint that reflects the environment (clearcoat or metalness + env map), glass windows, four wheels with tyres and rims that **rotate with speed and steer into curves**, slight body roll and suspension bob, headlights and red tail lights that switch on at dusk (emissive + one spotlight pair or a projected light cone). The car sits on the road: all four wheels touch the surface. |
| Driving | The car drives the loop automatically at a set speed (default 60 km/h, 0-140 adjustable), slows slightly in tight curves, follows the road's centre of its lane, never leaves the road or clips through terrain. |
| Trees | At least 3,000 instanced trees of at least three kinds (e.g. pines/conifers, broadleaf deciduous, birches or cypress), seeded placement in forests and clusters on hillsides plus some lone trees in fields, none on the road or the verge. Varied scale and colour, gentle wind sway. Distant trees cheap (merged/instanced low-detail or billboards) so the count does not cost FPS. |
| Lighthouse | On a coastal cliff/headland 1.5-3 km from most of the route, visible in the default chase view for most of the loop. Tapered white tower with red (or black) bands, gallery railing, glazed lantern room, keeper's cottage at the base. At dusk and night: **a rotating light beam** (additive cone or volumetric sprite) that sweeps, a bright flashing lamp with bloom, and its light visible from far away. |
| Sea | A sea behind the headland reaching the horizon, with waves/reflections (`Water.js` or a custom shader), meeting a rocky shore at the cliff base. |
| Ground cover | Instanced grass tufts and wildflowers near the road and in meadows (density falls with distance), a few rocks and boulders, a fence or dry-stone wall along parts of the road. |
| Sky and light | Physical sky with sun from time of day, environment lighting from the sky (PMREM, regenerated only when time changes enough), soft sun shadows that follow the car (cascaded or a shadow camera that moves with it), hemisphere fill, fog / aerial perspective tinted by the sky, a few soft clouds. Golden hour looks warm, night is dark blue with stars and a moon, car lights and the lighthouse beam carry the scene. |
| Post-processing | Tone mapping (ACES or AgX), bloom (lighthouse lamp, headlights, sun), anti-aliasing (SMAA/FXAA or MSAA), mild vignette; optional AO and motion blur. Toggle with `post=0`. |

## Cameras

`chase` (default: behind and above the car, smoothed, lighthouse in frame most of the time), `hood`
(driver-ish view down the road), `side` (tracking shot beside the car), `orbit` (free OrbitControls around
the car), `drone` (high cinematic view over the hills that slowly circles the car), `lighthouse` (from the
lighthouse gallery looking back at the hills and the road).

## Controls panel (top-left, collapsible)

Time of day (0-24), play/pause day cycle, cycle speed, car speed (0-140 km/h), pause car, camera mode
buttons, wind strength, toggles (shadows, post-processing, fog, trees, grass, lighthouse beam, wireframe),
quality (low/high), regenerate seed, FPS and draw-call readout. Keyboard: 1-6 cameras, Space pause car,
N jump day/night, R regenerate, +/- speed. Title in the top right: `Coast Road`.

## URL parameters (for testing and the shot tool)

`seed=<int>` (deterministic landscape and tree layout), `time=<0-24>`, `paused=1` (freeze the day cycle,
wind and car so screenshots are repeatable), `cam=chase|hood|side|orbit|drone|lighthouse` (or `cam=1-6`),
`pos=<0-1>` (put the car at this fraction of the loop), `speed=<km/h>`, `quality=low|high`, `post=0|1`,
`ui=0` (hide the panel).

## Test contract: `window.__diag`

After the first rendered frame the page sets and keeps updating:

```js
window.__diag = {
  ready: true, seed, time, cam, quality,
  carPos,            // 0-1 along the loop
  carSpeedKmh,
  carRoadOffsetM,    // distance of the car centre from its lane centre, metres
  wheelGapM,         // max |wheel bottom - road surface| over the four wheels, metres
  roadLengthM, trees, treeKinds, grass,
  lighthouseOnScreen,   // true if the lantern room projects inside the frame and is not behind the camera
  beamOn, beamAngle,    // beam state and current rotation (radians)
  drawCalls, triangles, geometries, textures,
  frameMs            // average over the last 60 frames
}
```

`tools/shot.mjs` reads it; `tools/views.json` lists the review views.

## Acceptance checks (all must pass for goal_complete)

1. `node tools/shot.mjs --all` exits 0: zero console errors, page errors or failed requests in every view.
2. FPS >= 55 in every view at 1600x900 with `quality=high` (headless caps near 60), and `drawCalls` < 800.
3. `trees` >= 3000 with `treeKinds` >= 3; `roadLengthM` >= 2500.
4. The car stays on the road: sampling `__diag` at 20 positions (`pos=0, 0.05, ... 0.95`) gives
   `carRoadOffsetM` < 0.5 and `wheelGapM` < 0.08 at every one (write a check script, see T13).
5. The car moves: with `paused` unset, `carPos` advances and `carSpeedKmh` is within 20% of the set speed
   over a 3 s sample; wheel rotation changes between samples.
6. `lighthouseOnScreen` is true in the chase view at >= 14 of the 20 positions above, and in the
   `lighthouse`-facing review views.
7. Day cycle works: screenshots at time 10, 18.8 and 23 differ as expected (daylight; warm golden hour with
   long shadows; night with stars, car lights on and the lighthouse beam sweeping, `beamOn` true).
8. Every element in "Scene contents" is present and recognisable in at least one review screenshot (list
   which screenshot shows which element in the final handoff).
9. Rubric scores >= 4 on every line, judged by looking at the screenshots.
10. All controls work (checked through URL params and a script that drives the handlers, see T14).
11. Downloaded assets <= 80 MB in total, each listed in `assets/CREDITS.md` with source and licence; the page
    runs from `python3 -m http.server` with no build step.

## Quality rubric (score each 1-5 while looking at screenshots; all must reach >= 4)

- **Landscape**: hills read as real rolling countryside: varied slopes, valleys with haze, material
  blending by slope, no grid faceting or stretched textures near the camera. 5 = could be a frame from a
  driving game's photo mode.
- **Road and car**: road sits naturally in the terrain with markings and verges; the car is clearly a car
  with reflective paint, glass and spinning wheels, grounded with a contact shadow. 5 = nothing looks
  pasted on.
- **Vegetation**: forests and lone trees look like trees (not lollipops or cones on sticks), varied, dense
  where it should be, with grass and flowers near the road. 5 = no bare green carpet in the foreground.
- **Lighting and atmosphere**: soft shadows, sky-tinted ambient, believable golden hour and night, aerial
  perspective that gives depth. No pitch-black or blown-out areas.
- **Lighthouse and sea**: lighthouse recognisable at distance and up close, beam reads clearly at night,
  sea has waves and reflections, shoreline is clean.
- **Composition and motion**: chase view keeps the car and the lighthouse well framed; camera motion is
  smooth; car, wheels, trees and water move naturally; nothing jitters, pops or z-fights.

Write the scores into `.ai/handoff.md` each time you review.

## Reference

- An earlier run of this loop built a realistic Three.js r187 pagoda garden: `~/code/pi-test/src/`
  (`sky.js` Sky + PMREM + sun, `post.js` EffectComposer chain, `trees.js` instanced procedural trees,
  `vegetation.js` instanced grass with wind, `rng.js` seeded RNG, `ui.js` panel). Read them for working
  patterns, especially the PMREM and post setup; write this project's own code.
- Three.js r187 examples worth using: `webgl_shaders_sky` (Sky), `webgl_shaders_ocean` / `Water.js`,
  `webgl_geometry_terrain` and `ImprovedNoise` / `SimplexNoise`, `CatmullRomCurve3` + `TubeGeometry` /
  custom ribbon geometry for the road, `webgl_instancing_*` (InstancedMesh), `webgl_lod`,
  `webgl_materials_car` (car paint: clearcoat, env map), `UnrealBloomPass`, `SMAAPass`, `OutputPass`,
  `CSM` (`examples/jsm/csm/`) for cascaded shadows, `BufferGeometryUtils.mergeGeometries`.
- CC0 textures: ambientCG (https://ambientcg.com) or Poly Haven (https://polyhaven.com), 1K-2K JPG maps
  (asphalt, grass, rock, bark). A CC0 car model is allowed (Poly Haven, Kenney, Quaternius) if under
  5 MB; a procedural car is fine too.
