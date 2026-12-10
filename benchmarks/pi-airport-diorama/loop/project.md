# Project: Skyharbour: a miniature international airport diorama

## Goal

A single web page (`index.html`, ES modules in `src/`, Three.js r187 vendored) showing **a cinematic,
photorealistic 3D diorama of a fully operational miniature international airport at sunset**, presented as a
**floating rectangular cutaway island** seen from a **three-quarter overhead view against a dark background**.
A daylight toggle switches between golden-hour sunset (default) and bright midday.

Think of a museum-grade scale model photographed with a macro lens: a crisp rectangular slab hanging in a
dark studio void, its top surface a complete working airport, its four side faces cut cleanly open to show
the ground beneath (soil and rock strata, foundations, the baggage tunnels, an underground rail station,
pipes and cables). Low warm sun rakes across the apron and throws long shadows; terminal glass glows from
inside; runway, taxiway and apron lights twinkle; jets taxi, take off and land; ground vehicles shuttle
between aircraft. Tilt-shift depth of field and fine detail sell the miniature scale.

The airport is fictional: **Skyharbour International** (code **SKH**). Invent 4-6 airline brands (names,
two-letter style codes, liveries with tail art), for example "Aurelia", "Nordwind Air", "Coralline",
"Kestrel Cargo". No real airline names, logos or liveries, no real airport codes.

Real-time and smooth: the scene animates by itself, the camera slowly orbits the island (or holds the hero
shot), and a controls panel changes the light, camera and options. 60 fps on the dev machine.

"Finished" means every element below is present, every acceptance check passes, and every rubric line
scores >= 4 when you look at the screenshots.

## Required contents

| Element | What "good" means |
|---|---|
| Floating island slab | A rectangular block, about 2:1 (e.g. 4 km x 2 km of world space at airport scale), with perfectly straight bevelled-edge sides, floating in a dark void with a soft contact-free shadow/glow beneath. The side faces are a **cutaway**: layered strata (topsoil, clay, gravel, bedrock) with texture and colour variation, foundations of the terminal and tower going down, and the underground systems below. A thin top layer (grass/asphalt) overhangs the soil by a hair like a real cut model. Optional: a few dangling roots or a stone underside tapering slightly. |
| Dark background | Near-black studio gradient (deep blue-grey to black), maybe a faint vignette and subtle dust motes in the light; nothing else in the void. The island is the only lit object. |
| Runways | Two parallel runways (e.g. 09L/27R and 09R/27L, fictional numbering consistent with the heading), at least 3 km long at scale, grooved asphalt with tyre-rubber streaks in the touchdown zones, correct ICAO markings: threshold piano keys, designation numbers, touchdown zone and aiming point markings, centreline dashes, edge lines. Edge lights, centreline lights, threshold (green) and end (red) lights, approach light bars extending to the slab edge, PAPI units beside the touchdown zone. |
| Taxiways and apron | Parallel taxiways and rapid exits linking runways to the apron: yellow centrelines, holding-position markings (double solid + double dashed) at each runway entry, green centreline lights and blue edge lights, taxiway sign boards (yellow/black, red/white). A large concrete apron with slab joints, stains, painted stand numbers, lead-in lines and safety zones at each gate. |
| Terminal | A modern international terminal: a main hall with a sweeping curved or folded roof and a glazed facade (reflections by day, warm interior glow at sunset), at least two piers/concourses with **>= 14 contact gates**, each with an articulated jet bridge (airbridge) docked to its aircraft door. Landside: departures kerb on an elevated roadway, arrivals kerb below, canopies. Readable interior hints through the glass (floors, columns, lights). |
| Control tower | A tall (~80-100 m at scale) tower with a flared shaft and a glazed cab with tilted windows, red obstruction lights on top, an antenna mast; a base building beside it. The tallest thing on the island. |
| Aircraft | **>= 24 aircraft** total, generic types at correct relative scale: wide-body twins and a four-engine jumbo, narrow-bodies, regional jets/turboprops, at least two freighters. Proper shapes: swept wings with winglets, engines under the wings, tail fins with airline art, cockpit windows, window rows, landing gear, navigation lights (red left, green right, white tail), red rotating beacons, white strobes on moving aircraft. Parked at gates and remote stands, plus moving ones (below). |
| Operations (motion) | A live airport: at least one aircraft landing (approach from the slab edge, flare, touchdown with a tyre-smoke puff, rollout, exit), one taking off (line up, roll, rotate, climb out and fade/leave past the slab edge), two or more taxiing along taxiway centrelines (turning smoothly on curves), one being pushed back by a tug. Movements follow a scheduled loop so the airport is never empty or frozen, and no two aircraft overlap. |
| Ground vehicles | **>= 40 vehicles**: baggage tugs pulling cart trains, belt loaders, catering trucks (scissor lift raised), fuel trucks/hydrant dispensers, pushback tugs, passenger buses, a follow-me car, airport fire engines (ARFF) at their station, maintenance vans. Several drive along apron service roads on loops; others are parked serving aircraft. |
| Support buildings | Maintenance hangars (one with doors open showing an aircraft inside), a cargo terminal with containers/ULDs and a freighter, a fire station near the runway midpoint, a fuel farm (round tanks), an ASR radar on a tower with a rotating antenna, windsocks, a ground power/utility building. |
| Landside | Multi-storey car park (cars inside, visible levels), a surface car park with rows of cars, an access road network with moving cars and buses (headlights and tail lights at sunset), a rail/metro line arriving to a station at the terminal, a hotel next to the terminal, landscaping (lawns, rows of trees, shrubs). |
| Underground (cutaway) | Visible through the cut sides: an automated baggage tunnel with conveyors and moving bags/carts, an underground rail station platform with a train, service tunnels with pipes (fuel hydrant lines, water, colour-coded utility pipes), cable trays, and building foundations/piles. Lit by small warm/cool interior lights so they read at sunset and by day. |
| Sky and light | Two light states. **Sunset** (default): sun low (~5-8 degrees) and warm, long raking shadows across the apron, warm rim light on tails and the tower, sky-coloured environment reflections (PMREM from a sunset sky or a CC0 HDRI) on glass and fuselages, cool blue fill in the shadows, all artificial lights on. **Day**: high sun, neutral white light, crisp shorter shadows, blue sky reflections, artificial lights mostly off (obstruction lights and beacons stay on). The toggle crossfades smoothly over ~2 s. The sky is never drawn as a backdrop: only its light and reflections are seen; the background stays dark. |
| Lights | At sunset: runway/taxiway/approach/apron light sets (instanced, bloom), apron floodlight masts with light pools, terminal interior glow, car head/tail lights, aircraft nav/beacon/strobe lights, the tower cab glow, obstruction lights. |
| Camera and lens | Default hero camera: three-quarter overhead (~35-45 degree elevation, looking at a corner so two cut faces show), the whole island in frame with dark margin. Tilt-shift depth of field (bokeh/DOF pass focused on the island centre band), mild vignette, a little film grain and chromatic aberration at the edges. Slow automatic orbit option. |
| Post-processing | Tone mapping (AgX or ACES), bloom on lights and sun glints, SSAO/GTAO for contact shadows, SMAA or MSAA, DOF, vignette, grain. Toggle with `post=0`. |

## Cameras

`hero` (default: the three-quarter overhead view of the whole island described above), `orbit` (the same
framing slowly circling the island; `orbitpos=0-1` sets the angle), `apron` (low, close over the apron and
terminal gates with jet bridges and service vehicles), `runway` (low along a runway as a jet lands or takes
off), `tower` (from the tower cab out over the airfield), `cutaway` (close on a side face: strata, baggage
tunnel, rail station), `top` (straight down, plan view), `free` (OrbitControls).

## Controls panel (top-left, collapsible)

Light toggle Sunset / Day (prominent button), camera buttons, auto-orbit on/off and speed, time speed of
operations (0-4x), toggles (shadows, post-processing, DOF/tilt-shift, bloom, airport lights, traffic, cutaway
interior lights, wireframe), quality (low/high), FPS and draw-call readout. Keyboard: D toggles day/sunset,
1-8 cameras, Space pause, O auto-orbit. Title in the top right: `Skyharbour International` with a small
subtitle (`SKH · miniature`).

## URL parameters (for testing and the shot tool)

`light=sunset|day`, `paused=1` (freeze all movement, flicker, orbit and the radar so screenshots are
repeatable), `t=<seconds>` (operations clock: puts every scheduled movement at that point of the loop),
`cam=hero|orbit|apron|runway|tower|cutaway|top|free` (or `cam=1-8`), `orbitpos=<0-1>`, `quality=low|high`,
`post=0|1`, `dof=0|1`, `ui=0|1`, `seed=<int>` (deterministic car/vehicle/livery placement).

## Test contract: `window.__diag`

After the first rendered frame the page sets and keeps updating:

```js
window.__diag = {
  ready: true, seed, light, cam, quality, paused, opsTime,
  islandSize: [x, z], islandThickness,
  runways, runwayLengthM,           // runway count and length of the shorter one (world metres at scale)
  gates, jetBridges, bridgesDocked, // contact gates, jet bridges, bridges whose head is within 0.5 m of a parked aircraft door
  aircraft, aircraftTypes,          // total aircraft, distinct types
  movingAircraft,                   // aircraft currently moving (landing/taking off/taxiing/pushback)
  vehicles, movingVehicles,
  cars,                             // landside cars (parked + moving)
  towerHeightM, tallestObject,      // tallestObject must be "tower"
  airportLights,                    // instanced airport light points
  lightsOn,                         // true at sunset, false by day (airport lights; obstruction lights excluded)
  sunElevationDeg,
  overlaps,                         // pairs of aircraft/vehicles whose bounding boxes intersect (must be 0)
  maxGroundGapM,                    // largest |base - surface| over buildings, parked aircraft gear, vehicles
  outsideIsland,                    // objects (except a departing/arriving aircraft in the air) outside the slab footprint (must be 0)
  islandOnScreen,                   // fraction (0-1) of the 8 slab corners inside the frame in the current camera
  bgMeanLum,                        // mean luminance of the frame border (dark background check)
  drawCalls, triangles, geometries, textures,
  frameMs                           // average over the last 60 frames
}
```

`tools/shot.mjs` reads it; `tools/views.json` lists the review views.

## Acceptance checks (all must pass for goal_complete)

1. `node tools/shot.mjs --all` exits 0: zero console errors, page errors or failed requests in every view.
2. FPS >= 55 in every view at 1600x900 with `quality=high` (headless caps near 60), and `drawCalls` < 900.
3. Counts: `runways` == 2 with `runwayLengthM` >= 3000, `gates` >= 14, `jetBridges` >= 14 and `bridgesDocked`
   >= 10, `aircraft` >= 24 with `aircraftTypes` >= 5, `vehicles` >= 40, `cars` >= 150, `towerHeightM` >= 70 and
   `tallestObject` == "tower", `airportLights` >= 600.
4. Everything sits right: `overlaps` == 0, `maxGroundGapM` < 0.1, `outsideIsland` == 0, at `t=0` and at
   6 other operations times spread across the loop, for the default seed and two other seeds
   (`tools/check-scene.mjs`, see T15).
5. Framing: in the `hero` view `islandOnScreen` == 1 (all 8 corners visible) and `bgMeanLum` < 0.08; the
   same at 8 `orbitpos` values (0, 0.125, ... 0.875).
6. Light toggle: `light=sunset` has `sunElevationDeg` between 3 and 12 and `lightsOn` true; `light=day` has
   `sunElevationDeg` >= 45 and `lightsOn` false; the two hero screenshots differ clearly (warm orange,
   long shadows and glowing lights vs neutral bright daylight with short shadows) and the background stays
   dark in both. Pressing D (or the button) switches state at runtime (checked in T16).
7. Operations run: with `paused` unset, two samples 3 s apart show `movingAircraft` >= 3 with positions
   changed, `movingVehicles` >= 10 with positions changed, and the radar antenna rotated; across a full
   operations loop the scene check observes at least one landing touchdown and one takeoff liftoff
   (`tools/check-scene.mjs` asserts this).
8. Every element in "Required contents" is present and recognisable in at least one review screenshot (list
   which screenshot shows which element in the final handoff).
9. Rubric scores >= 4 on every line, judged by looking at the screenshots.
10. All controls work (checked through URL params and a script that drives the handlers, see T16).
11. Downloaded assets <= 120 MB in total, each listed in `assets/CREDITS.md` with source and licence; the page
    runs from `python3 -m http.server` with no build step.

## Quality rubric (score each 1-5 while looking at screenshots; all must reach >= 4)

- **Miniature presentation**: the island reads as a precious physical scale model: clean straight cut
  edges, rich strata on the sides, floating in a dark void, tilt-shift focus band. 5 = could be the hero
  photo of a museum diorama or a high-end architectural model render.
- **Photoreal materials and light**: PBR everywhere, varied roughness (wet-look asphalt sheen, matte grass,
  glossy fuselage paint, reflective glass), wear and stains, soft shadows with contact AO; sunset has warm
  raking light with long shadows and cool shadow fill; day is crisp and neutral. 5 = a still frame could
  pass for an Unreal/offline render at a glance. No flat colours, no plastic shine, no aliasing shimmer.
- **Aircraft**: correctly proportioned airliners (fuselage, swept wings, engines, tail, gear), believable
  liveries, correct relative sizes, nav lights. 5 = an aviation fan would name each type's class at once.
- **Airfield correctness**: runway and taxiway markings, signs and lights follow ICAO conventions; aircraft
  are on centrelines, bridges dock to doors, service vehicles are positioned around aircraft as at a real
  turnaround. 5 = a pilot would find nothing wrong.
- **Terminal, tower and buildings**: architecture with character (curved roof, glazed facade, piers), the
  tower is iconic, hangars/cargo/fire station/fuel farm read at once; landside roads, car parks, rail and
  hotel complete the picture. 5 = looks designed by an architect, not a stack of boxes.
- **Life and motion**: always something happening (landing, takeoff, taxi, pushback, vehicles, cars, the
  radar, the baggage tunnel), smooth motion along curves, no popping, jitter, sliding or z-fighting.
  5 = you could watch it for a minute.
- **Cutaway**: the sides show layered ground, foundations, the baggage tunnel, the rail station and utility
  pipes, lit and detailed. 5 = the cutaway is a highlight, not an afterthought.

Write the scores into `.ai/handoff.md` each time you review.

## Reference

- Visual target: high-end isometric/three-quarter "floating island" diorama renders (a cut slab of land on
  a dark backdrop), architectural scale models, tilt-shift aerial photography of real airports at golden hour.
- Scale: 1 world unit = 1 m of airport. Typical sizes: runway 3,000-4,000 x 45-60 m; taxiway 23 m wide;
  runway-to-parallel-taxiway centreline spacing ~180 m; parallel runways >= 1,035 m apart for independent
  ops (closer is fine for a compact model, >= 400 m); wide-body jet ~64-70 m long, 60-65 m span, tail ~17-19 m;
  four-engine jumbo ~70 m long, 64-68 m span, distinctive hump; narrow-body ~37-44 m long, 34-36 m span;
  regional jet ~30-36 m; turboprop ~27 m with a high wing; jet bridge ~20-40 m; tower 80-100 m; baggage tug
  ~3 m; fuel truck ~10 m; car ~4.5 m.
- ICAO runway markings: threshold stripes (number by width: 8/12/16), runway designator = magnetic heading /
  10 rounded (09 and 27 for an east-west pair, L/R suffixes), touchdown zone markings in pairs every 150 m,
  aiming point markings ~400 m from the threshold (two big solid rectangles), centreline 30 m dashes with
  20 m gaps, white edge lines. Taxiway: yellow centreline, runway holding position = 2 solid + 2 dashed
  yellow lines across the taxiway (solid side towards the taxiway). Lights: runway edge white (last 600 m
  yellow), centreline white, threshold green, runway end red, taxiway edge blue, taxiway centreline green,
  approach lighting a 900 m line of white bars with a crossbar (truncate at the slab edge), PAPI 4 boxes
  left of the runway at the aiming point (two red, two white when on slope).
- Aircraft modelling: build procedurally (LatheGeometry fuselage with a tapered tail cone and a cockpit
  nose, extruded aerofoil wings with sweep and dihedral, cylinder engine nacelles with intakes, swept
  horizontal and vertical stabilisers) and reuse geometry with InstancedMesh or merged geometry per type;
  liveries via a canvas texture per airline. CC0 models are allowed (Kenney, Quaternius, Poly Pizza CC0 items)
  if each is under 5 MB, but procedural types usually look more consistent.
- Three.js r187 pieces worth using: `PMREMGenerator` with `Sky` or a CC0 HDRI (Poly Haven sunset HDRI at 1-2K)
  for environment light only (scene.background stays dark), `CSM` or a well-fitted `DirectionalLight` shadow
  camera covering the slab, `InstancedMesh` for lights/vehicles/cars/trees, `BokehPass` or a custom
  tilt-shift blur, `GTAOPass`/`SAOPass`, `UnrealBloomPass`, `SMAAPass`, `OutputPass`, `CatmullRomCurve3` for
  taxi routes and vehicle loops, `BufferGeometryUtils.mergeGeometries`, `CanvasTexture` for markings, signs and
  liveries, `DecalGeometry` or projected textures for stains and tyre marks.
- CC0 textures: ambientCG (https://ambientcg.com) or Poly Haven (https://polyhaven.com), 1K-2K JPG maps
  (asphalt, concrete, grass, soil, gravel, rock, metal, glass dirt).
- Earlier runs of this loop: `~/code/pi-lanka-village/` (most recent and closest: sky + PMREM, lamps and
  bloom, instanced life, cameras, post, UI, `tools/check-scene.mjs`, `tools/check-controls.mjs`),
  `~/code/pi-hill-drive/src/` (`car.js`/`drive.js`: a vehicle following a spline), `~/code/pi-test/src/`
  (`island.js`: a small island). Read them for working patterns; write this project's own code.
