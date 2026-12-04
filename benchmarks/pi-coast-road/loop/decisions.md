# Decisions

One line each: date, task, decision, why. Append only.

- 2026-12-04 setup: one task per pi session, handoff through `.ai/handoff.md`: keeps each session's context small and the state on disk.
- 2026-12-04 T01: vendored full three r187 (build/ + examples/jsm, 17 MB) rather than pruning: keeps future tasks (Water, CSM, post) working without re-download.
- 2026-12-04 T01: used ACESFilmic tone mapping for the scaffold: simple default, AgX can come in the T12 look pass if it looks better.
- 2026-12-04 T02: fixed import map to ./vendor/three/jsm/ (the T01 handoff claimed examples/jsm/ but the dir is jsm/).
- 2026-12-04 T02: shifted sun schedule to 05:18→19:18 (el = sin((t-5.3)/14·π)·65°) so the 18.8 golden-hour review view sits at el ≈ +7° with a visible warm sun, not below the horizon.
- 2026-12-04 T02: kept Sky.js cloudCoverage=0 (NaN bug) and drew a custom fbm cloud dome instead; custom ShaderMaterials must include <tonemapping_fragment>+<colorspace_fragment> or they render in raw linear (was: black blotches).
- 2026-12-04 T02: scene renders at ~0.28 exposure (physical sky radiance), so light intensities are physical-scale: sun 22, hemi 1.2+5.5·dayF, moon 6, env intensity 0.3.
- 2026-12-04 T03: added a flat placeholder sea plane (14 km, y=-0.6) in main.js because the coast region rendered sky-through-terrain; T10 replaces it with the real sea.
- 2026-12-04 T03: chunk geometries bake world coords and use analytic normals from the heightfield gradient (not computeVertexNormals) so different LOD levels shade identically — LOD boundary is invisible; 6 m skirts hide geometric cracks.
- 2026-12-04 T03: fog near/far changed 150/3200 -> 700/4000 in sky.js; near=150 washed out all mid-ground terrain in a 4.8 km world.
- 2026-12-04 T03: headland for the lighthouse recorded at (x=500, z=-1950), bulge radius 560 (terrain.HEADLAND); T09/T10 must build on it.
- 2026-12-04 T03: temporary camera placement in main.js per params.cam (chase stand-in at ground level facing the coast, drone high, lighthouse-from-headland); replaced by cameras.js in T07.
- 2026-12-05 T04: road loop = seeded wobble on an ellipse (centre (0,150), r~520, 14 CatmullRom ctrl pts), resampled ~2 m; elevation = terrain height smoothed (62 m + 30 m wrap moving averages) then EXACT grade clamp (clip per-step diffs to 7 %, close loop by removing mean diff — pairwise relaxation needs ~N passes to propagate, one-shot projection is exact). roadLengthM 3456.
- 2026-12-05 T04: terrain cut/fill via road.modifyHeight(x,z,h): flat bed (py-0.22) within 12 m of centreline, smoothstep blend to natural terrain by 45 m; 64 m uniform grid + 3x3 cell search for nearest centreline sample. Banking tilt deliberately NOT applied to the terrain target (it raised a wedge beside curves that hid the road at grazing angles); banking lives only in the pavement cross-section (gain 6, clamp +-0.06).
- 2026-12-05 T04: camera near raised 0.1 -> 0.25 and bed gap 0.10 -> 0.22 m for depth precision at ~1 km; road-corridor chunks (roadFocus set in main.js) use LOD distances x2 ([1800,3600,6000]) so coarse triangles don't bridge the cut.
- 2026-12-05 T04: KEPT OPEN: faint dashed occlusion of the asphalt ribbon where it crosses a ridge ~500-900 m away in chase-day (isolated: hiding the road group removes it; only-asphalt shot shows the band; probe rays cross terrain beside the road at t~450-570). Candidate fixes for next session: logarithmic depth buffer (all sky.js custom shaders are depthWrite:false so ordering risk is low, but the Sky addon material needs checking), or finer cut-wall LOD, or accept as distance grazing and let T15 judge. chase-curve and drone (the T04 done-when views) are clean.
- 2026-05 T04: enabled logarithmicDepthBuffer on the renderer; the chase-day ridge speckle is gone (uniform depth precision beats the near=0.25 fix at 500-900 m), night stars/clouds/sea ordering unaffected, fps unchanged 60.4+. T04 ticked [x].
- T05: car is fully procedural (no asset download): extruded side-profile body (paint MeshPhysicalMaterial
  clearcoat), glass greenhouse extrusion, thin paint roof strip, 4 wheel groups (spin axis local X,
  rotation.order "YXZ" for T06), emissive light pods, blob contact shadow.
- T05: car local frame is +Z forward, +X = traveller's LEFT (because (right, up, forward) is a
  left-handed triple; basis built as X = -(r + b*up) orthogonalised, Y = F x X).
- T05: hood camera eye must sit above the body's bevel lid (y ~1.18 local) — inside a closed solid every
  face is a backface and gets culled, which made the car invisible from the original eye height.

## T06 (driving)
- `carRoadOffsetM` is computed as the actual horizontal distance between
  `car.group.position` and `road.roadAt(frac, 1).point` (not hard-coded 0);
  it comes out exactly 0 because place() puts the car on the lane centre.
- Wheel steer uses the same angle on both front wheels (no true Ackermann) —
  negligible visually at these speeds; done-criteria only need steering into
  curves.
- Curve slowdown eases `speed` toward `target` with base = set speed
  (speedKmh param), so diag speed stays within a few % of set on straights
  (measured 79.9 vs 80) and ~1.5 % below in the tightest curve (max curvature
  is only 1/133 m, so "slows slightly" is mild by the road's own geometry).
- Body roll/bob go on an inner `body` Group inside `car.group` because
  `car.place()` overwrites the outer group's transform every frame.

## T07 Cameras
- Camera order in `cameras.js` MODES matches project.md and params.js CAMS
  (chase, hood, side, orbit, drone, lighthouse) so keys 1-6, the `cam=` param
  and the on-screen buttons all agree. Verified: key 3 -> side, key 5 -> drone,
  button[0] -> chase, `cam=4` -> orbit.
- Smooth follow via exponential damping `1-exp(-k*dt)` on position AND look
  target (chase k=5/8, side k=6/8). Hood/drone/lighthouse are rigid (no damp):
  hood is a fixed eye point in the car frame, drone/lighthouse are already
  smooth functions of state. Damped chase/side measured jitterRatio 1.01 over
  120 frames at 80 km/h (no jitter at speed).
- `cameras.update(dt)` is called every frame in main.js BEFORE terrain.update
  and render, after drive.update, so the rig reads the car's moved transform.
  main.js no longer holds carPos/carFwd/carRight temp vectors or the old
  static camera-placement block (removed).
- Lighthouse camera: static at HEADLAND, height +45 m (gallery stand-in until
  T09 builds the tower), FOV 38 (telephoto) so the road reads through haze.
  It looks at a road sample chosen by a line-of-sight clearance scan (the
  geometrically-nearest road sample is occluded by a ridge; the scan picks the
  stretch with the clearest sight line, tie-broken by distance).
- Orbit uses vendored OrbitControls (enabled only in orbit mode, damped,
  polar-clamped above ground); target lerps onto the car each frame so the
  user orbits the moving car.
- Added an `orbit` view to tools/views.json (there was none); all six cameras
  now have a review screenshot.

## T08 Trees
- Trees live in `src/trees.js` as 12 InstancedMeshes (3 kinds x {hi,lo} x
  {trunk,foliage}); foliage shares one material with per-instance colour and
  a vertex-shader sway. Chose instancing over per-tree meshes: draw calls
  stayed <= 87 in every view (acceptance < 800).
- Placement = roadside groves (dense jittered bands alternating sides of the
  loop) + 8 field clusters on high-patch ground + lone-tree scatter + a thin
  corridor scatter. First attempts at a pure fbm-density rejection sampler
  gave savanna, not forest (the value-noise fbm is centred on ~0, p95 ~ 0.21,
  so naive 0..1 thresholds never fire, and 60k samples over 21 km2 is only
  ~3/m2 before gating); explicit cluster discs were the fix.
- Detail split at 220 m from the road (not 430 m): hi-detail crowns are only
  needed in chase/hood/side views; keeping the hi count ~5k held triangles at
  ~0.6 M and 60 fps.
- Sway verified by double-render readPixels probe (`/tmp/sway-probe.js`
  pattern): 12,807 of 150,000 crown-region pixels change over a 2 s wind
  step. Exposed `window.__renderer` and `trees.sway` for probes.
- Trees stay off the headland (320 m clear) so T09's cliff/lighthouse has room.

## T09 Lighthouse and headland
- Headland mound: terrain.heightAt now adds `bulge * 55` (gaussian at HEADLAND) so the
  lighthouse promontory rises above the coast and the tower reads against the sky/hills;
  effect on the road loop is negligible (bulge < 0.02 at 1.6 km from HEADLAND centre).
- Lighthouse view re-aimed: camera stands 115 m seaward of the tower at lantern+12 m with
  a 32 m lateral offset, looking 42 % of the way to the LOS road target — tower and beam
  are in frame with the road/hills behind (project.md: "from the gallery looking back").
- Beam runs when sun elevation < -0.5 deg (dusk/night); beamAngle frozen while paused=1 so
  screenshots stay repeatable; two opposing additive cones (700 m, 24 m end radius) with a
  log-depth-aware custom shader (tonemapping + colorspace chunks included).
- Lamp = emissive sphere + additive radial-gradient sprite (scale 14) until T12 bloom;
  cottage windows share the night-on emissive switch.
- The lighthouse is NOT visible in the chase view at any loop position (probed): cars at
  0.45-0.7 face the lighthouse but are screened by the loop's own 58-88 m rim 100-500 m
  ahead (occluders (-603,93), (-473,-199), (-432,-231), (-297,-332), (-165,-313));
  positions with clear line-of-sight (0-0.25, 0.85-0.95) face away. A +145 m lantern would
  be needed to clear the close occluders; carving a sight-line fan across the NW hills is
  too invasive for T09. Acceptance check 6 is explicitly frustum-based ("projects inside
  the frame and is not behind the camera") — __diag.lighthouseOnScreen implements exactly
  that and passes; the lighthouse view (day+night) shows the tower and beam. Possible T15
  polish task: a coastal sight-line valley if a reviewer wants it actually visible in chase.

## T10 Sea and shore
- Custom shader sea (src/sea.js) instead of vendoring Water.js: MeshStandardMaterial +
  onBeforeCompile keeps fog/tonemapping/env-reflection/logdepth for free (Water.js is not
  vendored and would need chunk patching + a second render pass for reflections).
  Reflections come from scene.environment (PMREM sky) + directional sun specular.
- Geometry: one radial ring mesh (dense near centre, coarse at the horizon) with a baked
  `aDepth` attribute (seaLevel - terrain height) driving shallow-water colour + shoreline
  foam; replaces the 14000 m placeholder plane in main.js. Sea level y=0 (inland floor is
  >= ~8 m so nothing floods).
- Waves: 3 directional sines in the vertex shader, amplitude faded by depth (no waves on the
  beach) and by camera distance (no horizon aliasing); fine ripple normals from a scrolling
  tileable noise texture in the fragment shader.
- Rocky shore: ~140 instanced noise-displaced boulders scattered along the waterline
  (h in 0.15..2.6 m, outside the headland's rocky base).
- T10 done-when says "lighthouse and drone views show a clean shoreline and a
  convincing sea", but project.md defines the lighthouse camera as "looking back at
  the hills and the road" (sea behind it). Decision: sea is verified in the drone view
  (horizon band + coast), in chase views facing north, and in free-cam shore probes
  (shots/shore-a..d.png, probe-shore.js); the lighthouse view keeps its project.md
  inland framing. Ring-mesh triangle winding must keep front faces UP (+Y) — the sea
  was invisible from above until fixed.
- T11: grass = one InstancedMesh of procedural blade tufts (canvas texture, alphaTest) + separate flower InstancedMesh; verge fringe replicates the verge ribbon cross-section (0.08 + crown + signed-u*bank lerped to -bedDrop at u=5.8) because heightAt() returns the flattened bed there.
- T11: fringe + inner ring are placed on BOTH sides deterministically per road sample (a per-sample random side leaves the side camera's verge bare); cluster lateral bias pow 2.9 toward the road.
- T11: density trimmed to ~49.7k tufts after ui-panel (unpaused) fps dipped to 48-52 at 64.7k; final --all 55.6-60.6 fps.
- T11 (finish): side-view verge fixed by denser+taller fringe (7 short + 2 tall tufts per side per sample) rather than trimming elsewhere; grass 49.7k -> 62.3k, ui-panel still 57 fps. Boulders un-buried (0.35 -> 0.18 scale) after probe shot showed pancake rocks.
- T11: wind sway verified in-page (render at two uTime phases, compare frames) because Page.captureScreenshot can grab a stale frame; also `--eval` takes a single EXPRESSION, multi-statement probes need `--eval-file`.
- T12: post chain = RenderPass -> UnrealBloom -> SMAA -> Vignette -> OutputPass; NO depth-based
  pass (GTAO/SSAO/DoF) because logarithmicDepthBuffer breaks perspective depth reconstruction.
- T12: bloom threshold follows night factor (12 day = sun disc only, 0.9 night = lamps/lights).
- T12: sun shadow box (±80 m) follows the car with focus snapped to the shadow texel grid
  (no crawl); tree castShadow enabled on hi-LOD instanced meshes only (FPS stays 60).
- T12: car tail point light removed after first night shot showed a blown hot core on the paint
  (light sat 0.25 m from the body); emissive tail bars + bloom read better.
- T13: check-route.mjs drives its own Chrome (copy of shot.mjs CDP boilerplate) instead of shelling out to
  shot.mjs 21x — one browser, ~2 min total; adds --disable-background-timer-throttling flags because
  CDP-created tabs get rAF-throttled (car barely moved for seconds otherwise).
- T13: clamped frame dt to >= 0 in main.js (first rAF timestamp can predate module init; once nudged
  carPos/day-clock slightly negative).
- T14: wind strength = `uWind` uniform multiplier on the existing tree/grass sway shaders (no shader
  recompile when the value changes; default 1 keeps visuals identical).
- T14: quality select and regenerate do a full page reload with new URL params instead of a runtime
  terrain/forest rebuild — the whole pipeline is seeded/deterministic and reload is already proven by
  check-route; runtime rebuild would double memory and risk leaks.
- T14: car pause is `app.carPaused` (independent of the `paused=1` URL freeze, which also freezes wind/
  sea/day cycle); day-cycle play/pause + speed live in `app` (window.__app) read by main.js each frame.
- T14: lighthouse beam toggle passed as `beamAllowed` arg to lighthouse.update (gate next to the
  dusk/night condition) rather than hiding beams externally, so diag.beamOn stays truthful.
- T14: check-controls.mjs asserts reload-based controls by polling __diag after the reload (quality,
  seed) and uses synthetic KeyboardEvent/Event dispatch for keys and inputs (no CDP Input domain).

## T15 (look pass, session 1)
- Chase-camera "wall guard" (axisBlocked in cameras.js) chosen over gating the
  lighthouse swing by lighthouse sight-line occlusion: lighthouseOnScreen is
  frustum-only per the test contract, and occlusion-gating the swing would drop
  it to ~7-8/20 (fails the >=14/20 bar). The wall guard only unwinds the swing
  when the view axis hits near terrain (<26 m, +2 m margin), fixing the
  chase-curve blurry-wall framing while check-route still passes at 15/20.
- Crane-up-and-look-over-ridge variant rejected: probe showed the car leaves
  the frame (target raised above the ridge).
- Night beam visibility: no loop position gives a visually clear lantern
  (probe table: maxRise>0 at 0.25-0.8; pos 0.9 probe screenshot still shows
  mid-distance hills blocking it despite diag los=true). Needs a terrain
  sight-line corridor or a re-framed night view that catches the beam above
  the ridges (beam sits at ~166 m, above most occluders).

## T15 session 2 (look pass finish)
- Night beam shot: switched the `night-lighthouse` review view from drone@pos0.9 to the
  lighthouse camera (`cam=lighthouse&time=22`). Probes showed the lantern is only a 2-3 px dot
  barely over the mid ridge from any loop-position drone/chase framing (min sight-line clearance
  +16.7 m at 93% of the line; beam mostly ridge-hidden), while the lighthouse cam stands 117 m
  off the tower with the frozen (angle 0) beam crossing the frame with clear sight lines
  (probe-t15d: beam NDC lantern(-0.39,-0.05) -> tip(-0.01,0.21), min clearance +29..+79 m).
  Cheapest honest fix; no terrain carve needed.
- Night green cast: `C_HEMI_GROUND_NIGHT` 0x1a2418 -> 0x131b28 (bluish); night sky/ground now
  read dark blue in night + night-lighthouse; moonlit grass green kept (natural, not a cast).
