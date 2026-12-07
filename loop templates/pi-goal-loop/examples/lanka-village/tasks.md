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
  Create `tools/views.json` with the review views (all with `paused=1&ui=0`): bund-day (`cam=bund&time=10`),
  bund-dusk (`cam=bund&time=18.5`), village (`cam=village&time=9`), paddy (`cam=paddy&time=8`),
  temple (`cam=temple&time=15`), drone (`cam=drone&time=12`), walk-path (`cam=walk&time=16&walkpos=0.3`),
  morning-mist (`cam=bund&time=6.8`), night (`cam=temple&time=22`), poya (`cam=bund&time=22&poya=1`),
  ui-panel (`ui=1&time=10`).
  Done when: `node tools/shot.mjs --all` exits 0 and `__diag.ready` is true in every view.
- [ ] **T02 Sky, sun and atmosphere.** Physical Sky, sun direction from `time` (latitude ~8 N, the sun high
  at midday), PMREM environment from the sky (regenerated only when time moves enough), directional sun,
  hemisphere fill, warm haze fog matching the horizon, moon light and a star field at night, `poya=1` full
  moon, a few soft clouds, morning mist (low fog) around time 6-8.
  Done when: morning-mist, bund-day, bund-dusk and night screenshots look right (sky colour, light
  direction, mist in the morning, night is dark blue, not black).
- [ ] **T03 Terrain.** Seeded heightfield >= 2 km square: dry-zone plain, the tank basin (record its
  shoreline and water level), the slope below the bund for the paddy, low hills behind, one granite rock
  outcrop on the horizon. Chunked or LOD geometry so near terrain is smooth and far terrain cheap. Materials
  by slope/height: red-brown laterite, grass, scrub, grey rock, with textures or procedural detail. Expose
  `heightAt(x, z)` for everything that has to sit on the ground.
  Done when: drone and bund views show believable land with no faceting or seams near the camera, the rock
  outcrop is recognisable, and `heightAt` is used by a test object that sits on the ground.
- [ ] **T04 Tank and bund.** The earthen bund (flat top path, grassy slopes, 6-10 m high) closing the basin;
  the water surface with ripples and reflections; reeds, lily pads with flowers, dead trunks in the
  shallows; shoreline blending (no hard seam). Fill `tankAreaM2`, `bundLengthM`, `bundHeightM`.
  Done when: bund-day and drone views show a convincing tank held by a built-looking bund, with reflections;
  `tankAreaM2` >= 250000 and `bundHeightM` >= 6.
- [ ] **T05 Sluice, channels and paddy.** Stone sluice outlet in the bund, main channel and branches (ela)
  with water, >= 20 terraced paddy plots with niyara bunds, rice as instanced blades in rows with water
  showing between them, young and ripening fields, the pela watch hut on stilts. Fill `paddyPlots`.
  Done when: the paddy view shows flat terraced plots with bunds, rice and water, fed by a channel from the
  sluice; `paddyPlots` >= 20.
- [ ] **T06 Dagoba.** The white stupa on its rise (LatheGeometry for the profile): three basal rings,
  bubble or bell dome, square box, spire with ring mouldings, gilded pinnacle, subtle weathering; the
  sand courtyard with low wall, four entrances, flower altars. Fill `dagobaHeightM`, `dagobaOnScreen`.
  Done when: bund and temple views show a dagoba with the right parts in the right order (list them in the
  handoff against the screenshot); `dagobaHeightM` >= 20.
- [ ] **T07 Temple buildings.** Image house (white walls, clay-tile hipped roof), open preaching hall
  (columns, two-tier tile roof, upturned eaves), monks' quarters, bell on a frame or a small belfry, stone
  lamp posts, sand paths joining them to the dagoba courtyard.
  Done when: the temple view shows each building recognisably; nothing floats or sinks
  (`maxGroundGapM` < 0.15 for the temple group).
- [ ] **T08 Bo tree and flags.** The bo tree (wide crown, heart-shaped leaves on instanced leaf cards, a
  thick trunk) on its raised white-walled bodhighara, strings of Buddhist flags (correct band order) on the
  wall and across the courtyard, fluttering.
  Done when: the temple view shows the bo tree, its platform and the flags; zoom on the flags with an
  `--eval` camera move and check the band order in the screenshot.
- [ ] **T09 Village houses.** A house generator: wattle-and-daub walls (ochre, red-brown, some whitewashed),
  cadjan or straw thatch (thick, shaggy eaves) and a few clay-tile roofs, verandah with posts, door,
  windows, a separate kitchen hut; >= 12 houses placed near the paddy and the bund in compounds, varied size,
  roof and orientation, none on paths or in water. Fill `houses`.
  Done when: village and drone views show >= 12 varied houses that read as hand-built village houses;
  `houses` >= 12, `inWaterCount` == 0.
- [ ] **T10 Compounds and village details.** Swept-earth compounds, stick fences, a well with rim and well
  sweep, a bissa paddy store, clay pots, a cattle shed, a bullock cart, firewood, washing lines, banana
  clumps by the houses.
  Done when: the village view has no bare empty ground in the foreground and each listed item is visible in
  some screenshot (say which in the handoff).
- [ ] **T11 Trees and palms.** Seeded instanced vegetation, >= 5 kinds: coconut palms (>= 200, curved trunks,
  drooping fronds that sway), arecanut, jak and mango in home gardens, kumbuk along the bund, dry-zone forest
  on the hills; nothing in water, on paths, on paddy or through buildings; cheap distant trees. Fill
  `trees`, `treeKinds`, `palms`.
  Done when: drone, village and bund views show palms and trees that read as the real species; counts meet
  check 3; FPS >= 55.
- [ ] **T12 Paths, bridge and ground cover.** Red laterite footpaths linking houses, bund top, paddy and
  temple (worn into the terrain), a small bridge over the main channel, instanced grass and scrub with
  distance-based density, a few rocks.
  Done when: walk-path and village views show paths that connect the places and no bare flat green in the
  foreground.
- [ ] **T13 Life.** Water buffalo (>= 4) in the tank shallows, an egret flock (>= 8) flying a loop over
  the paddy, kitchen smoke from >= 2 houses, wind on palms, rice and flags, ripples. Fill `buffalo`,
  `egrets`, `smokeSources`. `paused=1` freezes all of it.
  Done when: bund-day and paddy views show buffalo and egrets; two `--eval` samples 3 s apart with
  `paused` unset show the egrets moved.
- [ ] **T14 Lamps, Poya and post-processing.** Clay oil lamps (pahana) on the dagoba terraces and the
  bodhighara wall, lamps in house windows, flicker, lit from dusk (time >= 18) to dawn; Vesak lanterns
  toggle; Poya full moon lighting the dagoba; sun shadows covering the near scene; EffectComposer chain
  (bloom, AA, output, vignette), `post=0` disables it, quality low/high changes resolution scale, shadow
  size and grass/rice density. Fill `lampsLit`.
  Done when: night and poya views show glowing lamps and a moonlit dagoba; `lampsLit` >= 40 at time 22 and
  0 at time 12; post on/off screenshots differ; FPS >= 55 with post on.
- [ ] **T15 Cameras, walk and scene check.** All seven cameras with smooth motion, the walk path (paddy ->
  village -> bund -> temple, looping), camera buttons and keys 1-7; `tools/check-scene.mjs` (drive Chrome as
  `~/code/pi-hill-drive/tools/check-route.mjs` does) that checks acceptance checks 4, 5 and 7 at the
  default seed and two others, prints a table, exits 1 on any failure.
  Done when: each camera has a review screenshot that frames what project.md describes, and the scene
  check exits 0 (quote its output in the handoff).
- [ ] **T16 Controls panel and controls check.** Everything in project.md "Controls panel", keyboard
  shortcuts, title; `tools/check-controls.mjs` that drives each control and asserts the effect through
  `__diag` (time, cam, poya, quality, toggles, lamps).
  Done when: the ui-panel screenshot shows the panel and the controls check exits 0.
- [ ] **T17 Look pass.** Review every view against the rubric, list the three weakest items, fix them,
  repeat until every rubric line is >= 4.
  Done when: rubric scores in the handoff are all >= 4 with a reason for each.
- [ ] **T18 Final review.** Run every acceptance check in project.md, write README.md (what it is, the
  saying and what each part means, how to run, cameras, controls, credits), save final screenshots to
  `docs/shots/` (commit these and confirm with `git ls-files docs/shots`), map each scene element to a
  screenshot in the handoff.
  Done when: all acceptance checks pass this session; then call `goal_complete`.
