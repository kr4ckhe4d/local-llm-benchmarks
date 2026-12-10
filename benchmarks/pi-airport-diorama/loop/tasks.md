# Tasks

Status: `[ ]` todo, `[~]` partial (finish first), `[x]` done. One task per session.
Each task must meet its **Done when** before it is ticked. Add new tasks at the right place when you find
work that is missing; split tasks that are too big (T05 -> T05a, T05b).
All tasks also require: `node tools/shot.mjs --all` exits 0 (once there is something to verify) and FPS >= 55.

- [x] **T01 Scaffold.** Vendor three@0.187.0 (`npm pack three@0.187.0`, copy `build/` and `examples/jsm/`
  into `vendor/three/`, delete the tarball), `index.html` with an import map, `src/main.js` with renderer
  (AgX or ACES tone mapping, sRGB output, shadows on, dark background), a camera, resize handling, seeded RNG
  (`src/rng.js`), URL parameter parsing (`src/params.js`, every parameter in project.md), the `window.__diag`
  contract with every field present (placeholder values allowed), an FPS meter. A placeholder rectangular
  slab (4000 x 2000 x ~300) with the hero camera framing it.
  Create `tools/views.json` with the review views (all with `paused=1&ui=0&t=40` unless noted):
  hero-sunset (`cam=hero&light=sunset`), hero-day (`cam=hero&light=day`), orbit-sunset
  (`cam=orbit&orbitpos=0.375&light=sunset`), apron-sunset (`cam=apron&light=sunset`), apron-day
  (`cam=apron&light=day`), runway-landing (`cam=runway&light=sunset&t=<touchdown time, fix in T11>`),
  tower (`cam=tower&light=sunset`), cutaway (`cam=cutaway&light=sunset`), cutaway-day (`cam=cutaway&light=day`),
  top (`cam=top&light=day`), ui-panel (`ui=1&light=sunset`).
  Done when: `node tools/shot.mjs --all` exits 0 and `__diag.ready` is true in every view.
- [x] **T02 Island slab, void and lens.** The floating slab: bevelled edges, cut faces with layered strata
  (procedural or textured soil/clay/gravel/rock bands with noise), top surface layer, underside, a soft glow
  or shadow under it; the dark studio background gradient with vignette; hero and orbit cameras with exact
  framing (all 8 corners visible, dark margin). Fill `islandSize`, `islandThickness`, `islandOnScreen`,
  `bgMeanLum`.
  Done when: hero-sunset and orbit-sunset show a clean floating cut slab with readable strata on two faces;
  `islandOnScreen` == 1 and `bgMeanLum` < 0.08 in both.
- [x] **T03 Sunset and day lighting.** Sun direction for both states (sunset ~6-8 degrees, warm; day ~60
  degrees, neutral), PMREM environment from a sunset/day sky or CC0 HDRIs (environment only, the background
  stays dark), directional shadow camera fitted tightly to the slab (high-res, soft), cool hemisphere fill,
  smooth ~2 s crossfade between states, `light=` param. Fill `light`, `sunElevationDeg`.
  Done when: hero-sunset and hero-day screenshots differ as acceptance check 6 says (look at both), shadows
  are crisp and cover the whole slab, background dark in both.
- [x] **T04 Airfield surfaces.** Ground layout on the slab: two parallel runways (>= 3000 m), parallel
  taxiways and rapid exits, the apron, service roads, grass between them. PBR asphalt and concrete (CC0
  textures or procedural) with joints, rubber streaks and stains; grass with variation. Keep a layout module
  (`src/layout.js`) with every coordinate other systems need (runway ends, taxi route curves, stand
  positions and headings, road loops). Fill `runways`, `runwayLengthM`.
  Done when: top and hero-day views show the full airfield layout with believable surfaces; counts met.
- [x] **T05 Markings and signs.** All runway and taxiway markings from the reference (threshold, designators,
  touchdown zone, aiming point, centreline, edges, holding positions, taxiway centrelines and lead-in lines,
  stand numbers, apron safety lines), taxiway sign boards, windsocks. Crisp at the apron camera distance
  (canvas textures or decal meshes, mipmapped, anisotropic filtering).
  Done when: the top view and an `--eval` close-up of a runway threshold show correct markings (describe
  them against the reference in the handoff).
- [x] **T06 Terminal and piers.** Main terminal hall (curved/folded roof, glazed facade with reflections and
  interior glow hints), two or more piers with >= 14 gates, departures/arrivals kerbs and elevated road,
  canopies, rooftop plant. Fill `gates`.
  Done when: hero-sunset and apron-sunset show an architecturally convincing terminal; `gates` >= 14.
- [x] **T07 Jet bridges, tower and support buildings.** Articulated jet bridges (rotunda, telescoping tunnel,
  cab, drive wheels) at every gate; the control tower (>= 70 m, tallest object); hangars (one open with an
  aircraft inside, added after T08), cargo terminal with ULDs, fire station, fuel farm, radar tower with
  rotating antenna, utility building. Fill `jetBridges`, `towerHeightM`, `tallestObject`.
  Done when: tower and hero views show every listed building recognisably; nothing floats or sinks
  (`maxGroundGapM` < 0.1 for buildings).
- [x] **T08 Aircraft models.** Procedural aircraft types (>= 5: four-engine jumbo, wide-body twin,
  narrow-body, regional jet, turboprop; freighter variants), correct proportions from the reference, PBR
  paint, window rows, cockpit, gear, engines, nav/beacon lights; 4-6 invented airline liveries via canvas
  textures (tail art, cheatline, name on fuselage). Park >= 20 aircraft at gates and remote stands on their
  lead-in lines; dock the jet bridges to the forward left door. Fill `aircraft`, `aircraftTypes`,
  `bridgesDocked`.
  Done when: apron-sunset and apron-day show recognisable airliners of different sizes with liveries and
  docked bridges; `aircraft` >= 20, `aircraftTypes` >= 5, `bridgesDocked` >= 10.
- [x] **T09 Ground support vehicles.** DONE: 133 GSE (121 static + 12 movers on 11 loops), overlaps == 0 at t=0/40/120; fixed NaN-mover bug in makePath (open paths dropped their last point) and GSE placement (belt a=8 left, catering a=6 right, fuel aligned with aircraft axis aft of wing box). Instanced GSE: baggage tugs with cart trains, belt loaders, catering
  trucks with raised boxes, fuel trucks/dispensers, pushback tugs, buses, follow-me car, ARFF engines,
  vans. Placed around parked aircraft as in a real turnaround; >= 10 driving loops on the service roads.
  Fill `vehicles`, `movingVehicles` (0 when paused is fine, track it anyway), `overlaps`.
  Done when: apron views show believable turnarounds at several gates; `vehicles` >= 40, `overlaps` == 0.
- [x] **T10 Operations: taxi and pushback.** DONE: `src/traffic.js` (PB pushback+taxi-out/return 600 s
  seamless loop at BE4 with tug + bridge undock/redock; BW1/BW2 clones on 480 s phased taxi cycles;
  R3 clone ping-pong on TWY-B; all pure functions of the ops clock), main.js wired (`movingAircraft`,
  `__three.traffic`); makePath fillet tangent-distance cap fixed (gentle corners used to detour
  hundreds of metres). Verified: --all 0 errors, fps>=56.6, calls<=562, overlaps 0; two 3 s-apart eval
  samples show >=2 movers; t=45/250/420 top+free-cam shots on centrelines; paused determinism and
  t=599.9 vs t=0.1 loop seam identical. An operations scheduler (`src/traffic.js`) driven by the ops
  clock `t`: aircraft follow taxi routes (CatmullRom curves from layout.js) at realistic speeds with smooth
  heading on curves and no overlaps (simple hold-short / spacing logic), a pushback by a tug from a gate,
  aircraft strobes/beacons on when moving. `paused=1` + `t=` reproduce any moment. Fill `movingAircraft`,
  `opsTime`.
  Done when: two `--eval` samples 3 s apart (paused unset) show >= 2 taxiing aircraft and a pushback moved
  along their routes; screenshots at three `t` values show them on centrelines.
- [x] **T11 Operations: landing and takeoff.** DONE: traffic.js landing (3 deg glide/flare/TD+smoke/rollout/RE-N3 exit/TWY-A taxi/fade at AP-N2) + takeoff (RE-N1 lineup/roll/rotate/climb/fade past east edge), 480 s periods phased 240 s; runway cam reframed to 09L TDZ, views.json t=28.5; --all green, phase probe records TD (27->29) and liftoff (292->310), movingAircraft 3-4. Landing (approach from the slab edge on a 3-degree glide
  path, flare, touchdown with tyre smoke puff, rollout, exit to a taxiway, then join the taxi system) and
  takeoff (line up, roll, rotate, climb out past the slab edge and fade), looped so there is always one of
  each per cycle; departing/arriving aircraft in the air are exempt from `outsideIsland`. Set the
  runway-landing view's `t` to a moment near touchdown.
  Done when: runway-landing shows an aircraft just above/at touchdown; probes over the loop record a
  touchdown and a liftoff; `movingAircraft` >= 3 unpaused.
- [x] **T12 Landside.** Access roads with moving cars and buses (instanced, head/tail lights at sunset),
  multi-storey car park with visible levels and cars, surface car park, rail line and terminal station,
  hotel, landscaping (lawns, tree rows, shrubs; instanced). Fill `cars`, `outsideIsland`.
  Done when: hero-sunset shows a complete landside; `cars` >= 150; `outsideIsland` == 0.
- [x] **T13 Underground cutaway.** DONE: recess carved (island.js CUT), underground.js (tunnels/station/pipes/foundations/lights/train, exhibit-scaled bores + 5 interior point lights + platform light lines), cutaway cam = close on side face (200,-115,1850 -> -150,-155,860 fov 30); --all green (0 errors, fps>=56.5, calls<=672); hero shows lit recess slot on +z face. What the cut faces reveal: baggage tunnel with conveyors and moving bags,
  underground rail station with a train, service tunnels with colour-coded pipes and cable trays,
  foundations and piles under the terminal and tower, small interior lights. Fit to the strata from T02.
  Done when: cutaway and cutaway-day show the tunnels, station and pipes clearly; hero-sunset shows hints of
  them on the cut faces.
- [x] **T14a Airport lights.** DONE: `src/lights.js` - 1106 instanced emissive points (runway edge white/
  yellow-in-last-600m, centreline, green thresholds, red ends, approach bars truncated at the slab edge,
  taxiway blue edges + green centrelines on TWY-A/B, PAPI pairs, forecourt lights, blinking obstruction
  lights always-on) + 18 apron floodlight masts with additive light pools; nightF crossfade (off by day,
  obstruction stays); twinkle/blink is a pure fn of opsTime; `terminal.setNight` dims the facade glow by
  day; `airportLights` filled (1106), `lightsOn` kept. Verified: hero-sunset/hero-day 0 errors, fps 56-57,
  drawCalls 687 sunset / 672 day.
  Done when: `airportLights` >= 600; lights on at sunset, off by day except obstruction; 0 errors.
- [x] **T14b Post-processing chain.** DONE: `src/post.js`: ScenePass (scene into private depthRT w/ DepthTexture)
  -> CopyPass -> custom depth-based AO pass -> custom tilt-shift DOF pass -> UnrealBloomPass -> SMAAPass ->
  OutputPass -> custom vignette+grain+CA pass; `post=0` and `dof=0` disable; quality low/high changes
  resolution scale, shadow size and AO; wired into main.js (diag drawCalls = scene-only calls);
  `cameras.focusPoint` per view for the DOF focus distance. Depth bug root-caused: WebGL feedback loop
  (tilt sampled the depth attachment of the FBO it wrote to -> GL_INVALID_OPERATION 1282 -> black frame);
  fixed by the private depthRT + copy architecture (see decisions.md). Tuned: uMaxBlur h*0.013,
  uRange clamp(focus*0.22, 320, 1600). Verified: post on/off differ (hero-sunset meanLum 0.070 vs 0.091),
  tilt-shift + bloom visible at hero, day clean, `--all` green (0 errors, fps 56.9-58.5, calls <= 687).
  Done when: hero-sunset shows the tilt-shift miniature look with bloomed light lines; post on/off
  screenshots differ; FPS >= 55 with post on; `--all` green.
- [x] **T15 Cameras and scene check.** All eight cameras with smooth motion and keys 1-8; auto-orbit;
  `tools/check-scene.mjs` (drive Chrome as `~/code/pi-lanka-village/tools/check-scene.mjs` does) that checks
  acceptance checks 4, 5 and 7 (three seeds, seven ops times, eight orbit positions, motion samples, one full
  ops loop for touchdown and liftoff), prints a table and exits 1 on any failure.
  Done when: each camera has a review screenshot that frames what project.md describes, and the scene
  check exits 0 (quote its output in the handoff).
  DONE: cameras.js rewritten (8 cams, 1.6 s smootherstep switch blends, keys 1-8 + O auto-orbit
  toggle, OrbitControls `free` with whole-island default pose, hero holds static); apron camera
  reframed to pier B west gate row; main.js `setOpsTime` seek hook; buildings exposes radarAntenna;
  views.json + `free` view; tools/check-scene.mjs PASS (checks 4/5/7, exit 0, quoted in handoff);
  --all 12 views 0 errors fps>=56.7; all eight camera screenshots reviewed.
- [x] **T16 Controls panel and controls check.** Everything in project.md "Controls panel", the D/1-8/Space/O
  keys, title and subtitle; `tools/check-controls.mjs` that drives each control through the DOM and asserts
  the effect through `__diag` (light toggle and crossfade end state, cam, orbit, ops speed, quality, toggles).
  Done when: the ui-panel screenshot shows the panel and the controls check exits 0.
- [x] **T17 Look pass 1: materials and light.** Review every view against the rubric, list the three
  weakest items for "Miniature presentation" and "Photoreal materials and light", fix them (texture
  detail, roughness variation, wear, AO, shadow softness, glass reflections, strata richness).
  Done when: those two rubric lines are >= 4 with a reason for each, written in the handoff.
  DONE: strata rebuild (island.js), tilt uMaxBlur h*0.019 + uRange min 420, concrete pour-tones/
  joints/stains/albedo 0.33, grass tonal range + mow bands, day exposure 0.72 + sun 3.9, terminal wall
  UV tiling + darker cladding, bloom threshold 1.5 (day veil gone, light points kept), aircraft nav/
  beacon lights dimmed by nightF (incl. traffic clone materials), views.json ui=0 for review views.
  --all 12 views 0 errors, fps 57.8-59.2, calls <= 700. Rubric scores in handoff: both 4.
- [x] **T18 Look pass 2: everything else.** DONE: cutaway package (station+train exhibit scale, back-wall tint, cam re-aim), hero zoom 6000 (probe), apron cam + hall airside glazing band, tower re-aim, touchdown smoke, viaduct girders/parapets, dark jumbo pylons (hidden by geometry - accepted), hotel stretch closed; day-apron pallor fixed at the post level (camera-height tilt scale + day-adaptive bloom threshold) plus darker/contrasty concrete. All seven rubric lines >= 4 with reasons in the handoff.
  Done when: rubric scores in the handoff are all >= 4 with a reason for each.
- [x] **T19 Final review.** DONE: all acceptance checks verified this session (--all exit 0, fps
  57.5-59.2, calls <= 700; check-scene PASS 4/5/7; check-controls PASS 14/14); README.md written;
  assets/CREDITS.md added (no downloads, three.js MIT); 12 final screenshots in docs/shots/ (committed);
  element->screenshot map + rubric scores in handoff. Run every acceptance check in project.md, write README.md (what it is, how to
  run, cameras, controls, the invented airport and airlines, credits), save final screenshots to
  `docs/shots/` (commit these and confirm with `git ls-files docs/shots`), map each required element to a
  screenshot in the handoff.
  Done when: all acceptance checks pass this session; then call `goal_complete`.
