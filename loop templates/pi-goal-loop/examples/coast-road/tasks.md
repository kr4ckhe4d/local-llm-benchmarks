# Tasks

Status: `[ ]` todo, `[~]` partial (finish first), `[x]` done. One task per session.
Each task must meet its **Done when** before it is ticked. Add new tasks at the right place when you find
work that is missing; split tasks that are too big (T05 -> T05a, T05b).
All tasks also require: `node tools/shot.mjs --all` exits 0 (once there is something to verify) and FPS >= 55.

- [ ] **T01 Scaffold.** Vendor three@0.187.0 (`npm pack three@0.187.0`, copy `build/` and `examples/jsm/`
  into `vendor/three/`, delete the tarball), `index.html` with an import map, `src/main.js` with renderer
  (ACES or AgX tone mapping, sRGB output, shadows on), a camera, resize handling, seeded RNG (`src/rng.js`),
  URL parameter parsing (`src/params.js`, every parameter in project.md), the `window.__diag` contract with
  every field present (placeholder values allowed), an FPS meter. A placeholder ground plane and a box.
  Create `tools/views.json` with the review views (all with `paused=1&ui=0`): chase-day (`cam=chase&time=10&pos=0.1`),
  chase-curve (`cam=chase&time=14&pos=0.42`), hood (`cam=hood&time=11&pos=0.6`), side (`cam=side&time=16&pos=0.25`),
  drone (`cam=drone&time=12&pos=0.75`), lighthouse (`cam=lighthouse&time=15`), golden-hour (`cam=chase&time=18.8&pos=0.3`),
  night (`cam=chase&time=23&pos=0.55`), night-lighthouse (`cam=drone&time=22&pos=0.9`), ui-panel (`ui=1&time=10&pos=0.1`).
  Done when: `node tools/shot.mjs --all` exits 0 and `__diag.ready` is true in every view.
- [ ] **T02 Sky, sun and atmosphere.** Physical Sky, sun direction from `time`, PMREM environment from the
  sky (regenerated only when time moves enough), directional sun, hemisphere fill, fog matching the horizon
  colour, moon light and a star field at night, a few soft clouds.
  Done when: day, golden-hour and night screenshots look right (sky colour, light direction, night is dark
  blue, not black).
- [ ] **T03 Terrain.** Large seeded heightfield (>= 3 km square) from layered noise: rolling hills, valleys,
  a coast with the land dropping to sea level on one side. Chunked or LOD geometry so near terrain is
  smooth and far terrain is cheap. Materials blended by slope/height (grass, meadow, dirt, rock) with
  textures or procedural normal detail. Leave a headland for the lighthouse (record its position).
  Done when: drone and chase views show believable hills with no faceting or seams near the camera.
- [ ] **T04 Road.** A closed spline loop >= 2.5 km that follows the terrain with gentle grades, ribbon
  geometry with asphalt, edge lines and dashed centre line, verges, banking in curves; carve/flatten the
  terrain under and beside it. Expose a function giving the road surface point, tangent and lane centre at
  any loop fraction (the car and the checks use it). Set `roadLengthM`.
  Done when: chase-curve and drone views show the road sitting in the terrain with no floating, sinking
  or z-fighting, and `roadLengthM` >= 2500.
- [ ] **T05 Car.** The car model (procedural or CC0 glTF): body, glass, paint with env reflections, four
  wheels with tyres and rims, headlights and tail lights (emissive). Place it on the road at `pos`.
  Done when: hood/side/chase views show a recognisable car sitting on the road; `wheelGapM` < 0.08.
- [ ] **T06 Driving.** Drive the loop at `speed` km/h (default 60), slow in tight curves, follow the lane
  centre, wheels rotate with distance and steer into curves, body roll and suspension bob, `paused=1` and
  the pause control freeze it. Fill `carPos`, `carSpeedKmh`, `carRoadOffsetM`, `wheelGapM`.
  Done when: two `--eval` samples 3 s apart (paused unset) show `carPos` advancing at the set speed within
  20%, and `carRoadOffsetM` < 0.5 at 5 positions you check.
- [ ] **T07 Cameras.** All six cameras from project.md with smooth follow (no jitter at speed), camera
  buttons and keys 1-6, `cam=` parameter.
  Done when: each camera has a review screenshot that frames what project.md describes.
- [ ] **T08 Trees.** Seeded instanced trees, >= 3 kinds, >= 3,000 total, forests and clusters on hillsides
  plus lone trees, none on the road or verges, scale/colour variation, wind sway, cheap distant trees
  (lower detail or billboards). Fill `trees`, `treeKinds`.
  Done when: chase and drone views show forests and lone trees that read as trees; FPS still >= 55.
- [ ] **T09 Lighthouse and headland.** Cliff/headland at the coast, lighthouse tower with bands, gallery,
  lantern room, keeper's cottage; lamp with bloom; rotating beam at dusk and night (`beamOn`, `beamAngle`);
  `lighthouseOnScreen`.
  Done when: the lighthouse is recognisable in the lighthouse and chase views, and the beam sweeps in the
  night views (`beamAngle` changes between two samples with paused unset).
- [ ] **T10 Sea and shore.** Sea to the horizon with waves and reflections, rocky shore and cliff base,
  sea fog/haze blending to the sky.
  Done when: the lighthouse and drone views show a clean shoreline and a convincing sea.
- [ ] **T11 Ground cover and details.** Instanced grass tufts and wildflowers by the road and in meadows
  (distance-based density), rocks, a fence or dry-stone wall along parts of the road, wind on grass.
  Fill `grass`.
  Done when: the hood and side views have no bare flat green in the foreground; FPS >= 55.
- [ ] **T12 Shadows, car lights and post-processing.** Sun shadows that follow the car (CSM or moving shadow
  camera), contact shadow under the car, headlights/tail lights on at dusk and night (light cones on the
  road), EffectComposer chain (bloom, AA, output, vignette), `post=0` disables it, quality low/high changes
  resolution scale, shadow size and grass density.
  Done when: post on/off screenshots differ visibly, night view shows headlight pools on the road, FPS >= 55
  with post on.
- [ ] **T13 Route check.** `tools/check-route.mjs` (may import from `tools/shot.mjs` or drive Chrome the same
  way) that samples the 20 positions of acceptance checks 4 and 6 and the movement check of 5, prints a table,
  exits 1 on any failure.
  Done when: the script exits 0 and its output is quoted in the handoff.
- [ ] **T14 Controls panel and controls check.** Everything in project.md "Controls panel", keyboard
  shortcuts, title; `tools/check-controls.mjs` that drives each control and asserts the effect through
  `__diag` (time, speed, cam, quality, trees/grass toggles, beam).
  Done when: the ui-panel screenshot shows the panel and the controls check exits 0.
- [ ] **T15 Look pass.** Review every view against the rubric, list the three weakest items, fix them,
  repeat until every rubric line is >= 4.
  Done when: rubric scores in the handoff are all >= 4 with a reason for each.
- [ ] **T16 Final review.** Run every acceptance check in project.md, write README.md (what it is, how to
  run, cameras, controls, credits), save final screenshots to `docs/shots/` (commit these), map each scene
  element to a screenshot in the handoff.
  Done when: all acceptance checks pass this session; then call `goal_complete`.
