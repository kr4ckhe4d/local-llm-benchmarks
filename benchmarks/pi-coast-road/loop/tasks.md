# Tasks

Status: `[ ]` todo, `[~]` partial (finish first), `[x]` done. One task per session.
Each task must meet its **Done when** before it is ticked. Add new tasks at the right place when you find
work that is missing; split tasks that are too big (T05 -> T05a, T05b).
All tasks also require: `node tools/shot.mjs --all` exits 0 (once there is something to verify) and FPS >= 55.

- [x] **T01 Scaffold.** Vendor three@0.187.0 (`npm pack three@0.187.0`, copy `build/` and `examples/jsm/`
  into `vendor/three/`, delete the tarball), `index.html` with an import map, `src/main.js` with renderer
  (ACES or AgX tone mapping, sRGB output, shadows on), a camera, resize handling, seeded RNG (`src/rng.js`),
  URL parameter parsing (`src/params.js`, every parameter in project.md), the `window.__diag` contract with
  every field present (placeholder values allowed), an FPS meter. A placeholder ground plane and a box.
  Create `tools/views.json` with the review views (all with `paused=1&ui=0`): chase-day (`cam=chase&time=10&pos=0.1`),
  chase-curve (`cam=chase&time=14&pos=0.42`), hood (`cam=hood&time=11&pos=0.6`), side (`cam=side&time=16&pos=0.25`),
  drone (`cam=drone&time=12&pos=0.75`), lighthouse (`cam=lighthouse&time=15`), golden-hour (`cam=chase&time=18.8&pos=0.3`),
  night (`cam=chase&time=23&pos=0.55`), night-lighthouse (`cam=drone&time=22&pos=0.9`), ui-panel (`ui=1&time=10&pos=0.1`).
  Done when: `node tools/shot.mjs --all` exits 0 and `__diag.ready` is true in every view.
- [x] **T02 Sky, sun and atmosphere.** Physical Sky, sun direction from `time`, PMREM environment from the
  sky (regenerated only when time moves enough), directional sun, hemisphere fill, fog matching the horizon
  colour, moon light and a star field at night, a few soft clouds.
  Done when: day, golden-hour and night screenshots look right (sky colour, light direction, night is dark
  blue, not black).
- [x] **T03 Terrain.** Large seeded heightfield (>= 3 km square) from layered noise: rolling hills, valleys,
  a coast with the land dropping to sea level on one side. Chunked or LOD geometry so near terrain is
  smooth and far terrain is cheap. Materials blended by slope/height (grass, meadow, dirt, rock) with
  textures or procedural normal detail. Leave a headland for the lighthouse (record its position).
  Done when: drone and chase views show believable hills with no faceting or seams near the camera.
- [x] **T04 Road.** A closed spline loop >= 2.5 km that follows the terrain with gentle grades, ribbon
  geometry with asphalt, edge lines and dashed centre line, verges, banking in curves; carve/flatten the
  terrain under and beside it. Expose a function giving the road surface point, tangent and lane centre at
  any loop fraction (the car and the checks use it). Set `roadLengthM`.
  Done when: chase-curve and drone views show the road sitting in the terrain with no floating, sinking
  or z-fighting, and `roadLengthM` >= 2500.
- [x] **T05 Car.** The car model (procedural or CC0 glTF): body, glass, paint with env reflections, four
  wheels with tyres and rims, headlights and tail lights (emissive). Place it on the road at `pos`.
  Done when: hood/side/chase views show a recognisable car sitting on the road; `wheelGapM` < 0.08.
- [x] **T06 Driving.** Drive the loop at `speed` km/h (default 60), slow in tight curves, follow the lane
  centre, wheels rotate with distance and steer into curves, body roll and suspension bob, `paused=1` and
  the pause control freeze it. Fill `carPos`, `carSpeedKmh`, `carRoadOffsetM`, `wheelGapM`.
  Done when: two `--eval` samples 3 s apart (paused unset) show `carPos` advancing at the set speed within
  20%, and `carRoadOffsetM` < 0.5 at 5 positions you check.
- [x] **T07 Cameras.** All six cameras from project.md with smooth follow (no jitter at speed), camera
  buttons and keys 1-6, `cam=` parameter.
  Done when: each camera has a review screenshot that frames what project.md describes.
- [x] **T08 Trees.** Seeded instanced trees, >= 3 kinds, >= 3,000 total, forests and clusters on hillsides
  plus lone trees, none on the road or verges, scale/colour variation, wind sway, cheap distant trees
  (lower detail or billboards). Fill `trees`, `treeKinds`.
  Done when: chase and drone views show forests and lone trees that read as trees; FPS still >= 55.
- [x] **T09 Lighthouse and headland.** Cliff/headland at the coast, lighthouse tower with bands, gallery,
  lantern room, keeper's cottage; lamp with bloom; rotating beam at dusk and night (`beamOn`, `beamAngle`);
  `lighthouseOnScreen`.
  Done when: the lighthouse is recognisable in the lighthouse and chase views, and the beam sweeps in the
  night views (`beamAngle` changes between two samples with paused unset).
  Note (T09 done): `src/lighthouse.js` tower+beam, headland mound in terrain.js, chase-camera
  swing toward the tower (decisions.md). Lamp bloom waits for T12 (emissive+glow sprite now).
  Beam is ridge-occluded in the `night` review view — T15 sight-line-valley polish candidate.
- [x] **T10 Sea and shore.** Sea to the horizon with waves and reflections, rocky shore and cliff base,
  sea fog/haze blending to the sky.
  Done when: the lighthouse and drone views show a clean shoreline and a convincing sea.
  Note (T10 done): `src/sea.js` ring mesh + patched MeshStandardMaterial (waves, baked-depth
  shallow/foam, ripple normals, scene fog); 140 shore boulders; drone re-framed (R150/H70) so the
  sea horizon is in frame. Lighthouse cam stays inland-facing per project.md; sea verified in
  drone + chase + shore probes (shots/shore-a..d.png).
- [x] **T11 Ground cover and details.** Instanced grass tufts and wildflowers by the road and in meadows
  (distance-based density), rocks, a fence or dry-stone wall along parts of the road, wind on grass.
  Fill `grass`.
  Done when: the hood and side views have no bare flat green in the foreground; FPS >= 55.
  Note (T11 done): verge fringe densified (7+2 tufts/side/sample, taller 1.25-1.85 m tufts),
  boulders less buried; sway pixel-verified (78.7k px change between uTime phases); rocks
  confirmed via free-cam probe (shots/rocks-probe.png); quality=low 60.6 fps, grass 47847;
  --all 0 errors, fps 57-60.6, diag.grass=62322.
- [x] **T12 Shadows, car lights and post-processing.** Sun shadows that follow the car (CSM or moving shadow
  camera), contact shadow under the car, headlights/tail lights on at dusk and night (light cones on the
  road), EffectComposer chain (bloom, AA, output, vignette), `post=0` disables it, quality low/high changes
  resolution scale, shadow size and grass density.
  Done when: post on/off screenshots differ visibly, night view shows headlight pools on the road, FPS >= 55
  with post on.
  Note (T12 done): `src/post.js` composer (bloom/SMAA/vignette/output, no depth pass — log depth);
  shadow box follows car (texel-snapped); car+hi-LOD-tree shadows; headlights/taills gated on
  dusk/night via sun elevation; post=0 fallback; quality low = 0.66x chain + 1024 shadows + 47847 grass.
  Verified: post on/off 159k px differ (vignette corners 176→156), night headlight pools, --all
  0 errors 57.4-60.6 fps.
- [x] **T13 Route check.** `tools/check-route.mjs` (may import from `tools/shot.mjs` or drive Chrome the same
  way) that samples the 20 positions of acceptance checks 4 and 6 and the movement check of 5, prints a table,
  exits 1 on any failure.
  Done when: the script exits 0 and its output is quoted in the handoff.
  Note (T13 done): exits 0 — offset 0.0000 at all 20 positions, gap <= 0.0007, lighthouseOnScreen
  17/20, movement 50.1 m/3 s at mean 59.8 km/h, wheels spin; exit-1 path verified. Also fixed a
  negative-first-frame dt in main.js and added background-throttling flags to the check's Chrome.
- [x] **T14 Controls panel and controls check.** Everything in project.md "Controls panel", keyboard
  shortcuts, title; `tools/check-controls.mjs` that drives each control and asserts the effect through
  `__diag` (time, speed, cam, quality, trees/grass toggles, beam).
  Done when: the ui-panel screenshot shows the panel and the controls check exits 0.
  Note (T14 done): src/ui.js panel (time/day-cycle/speed/pause-car/wind + 7 toggles + quality/regenerate
  + stats), keys Space/N/R/±; check-controls.mjs 36/36 pass exit 0; --all 0 errors 60.3-60.7 fps.
- [x] **T15 Look pass.** Review every view against the rubric, list the three weakest items, fix them,
  repeat until every rubric line is >= 4. Candidate polish from T09: a coastal sight-line valley
  from the NW loop toward HEADLAND so the lighthouse/beam are actually visible (not just
  frustum-on-screen) in chase views; the beam is not visible in the `night` review view (ridges).
  Note (session 1): chase-curve wall framing FIXED via wall guard in cameras.js (check-route
  15/20 los, --all 0 errors 60 fps). Remaining: night beam/lighthouse visibility in a review
  view + night green-cast; see handoff.
  Note (session 2, done): night-lighthouse review view re-framed to the lighthouse camera
  (`cam=lighthouse&time=22` — tower at 117 m with the beam crossing the frame, verified by probe +
  screenshot; no drone/chase loop position clears the mid ridge). Night hemi ground colour blued
  (`C_HEMI_GROUND_NIGHT` 0x1a2418 -> 0x131b28), green cast gone. All rubric lines >= 4 (scores in
  handoff). check-route PASS (los 15/20), check-controls 36/36, --all 0 errors 60.3-60.6 fps.
  Done when: rubric scores in the handoff are all >= 4 with a reason for each.
- [x] **T16 Final review.** Run every acceptance check in project.md, write README.md (what it is, how to
  run, cameras, controls, credits), save final screenshots to `docs/shots/` (commit these), map each scene
  element to a screenshot in the handoff.
  Done when: all acceptance checks pass this session; then call `goal_complete`.
  Note (T16 done): all 11 acceptance checks verified in-session — --all 0 errors 60.4-60.6 fps
  (drawCalls 114-151), check-route PASS (offset 0.0000, gap <=0.0007, los 15/20, 50.4 m/3 s @ 59.8
  km/h, wheels spin), check-controls 36/36, http.server smoke test 200s, 0 downloaded assets (see
  assets/CREDITS.md). README.md written, 11 final screenshots in docs/shots/, rubric all >= 4
  (re-judged by looking at every PNG). Called goal_complete.
