# Tasks

Status: `[ ]` todo, `[~]` partial (finish first), `[x]` done. One task per session.
Each task must meet its **Done when** before it is ticked. Add new tasks at the right place when you find
work that is missing; split tasks that are too big (T05 -> T05a, T05b).
All tasks also require: `node tools/shot.mjs --all` exits 0 (once the scene exists) and FPS >= 55.

- [ ] **T01 Scaffold.** Vendor three@0.187.0 (`npm pack`, copy `build/` and `examples/jsm/` into
  `vendor/three/`, delete the tarball), `index.html` with an import map, `src/main.js` with renderer
  (ACES or AgX tone mapping, sRGB output, shadows on), orbit camera, resize handling, seeded RNG
  (`src/rng.js`), URL param parsing, the `window.__diag` contract, an FPS meter. A placeholder ground disk
  and a box. Create `tools/views.json` with the review views (see project.md presets; use `paused=1&ui=0`
  plus a `time` for each, e.g. overview-day 9, pagoda 10, pond 11, torii 15, sunset-overview 18.5,
  night-overview 23, underside 12).
  Done when: `node tools/shot.mjs --all` exits 0 and `__diag.ready` is true in every view.
- [ ] **T02 Sky and lighting.** Physical Sky, sun direction from `time`, PMREM environment from the sky
  (regenerated when time changes enough, not every frame), directional sun with soft shadows sized to the
  island, hemisphere/fill light, fog matching the horizon, moon light + star field at night.
  Done when: day, sunset and night screenshots look right and shadows are crisp without acne.
- [ ] **T03 Floating island.** Terrain top (noise heightfield on a disk with a soft rim), rocky tapered
  underside (displaced cone with strata), edge transition, ground materials (grass/soil/rock, CC0
  textures or procedural with normal maps), hanging roots. Clouds/haze below.
  Done when: overview and underside views read as a believable floating island, no seams or holes.
- [ ] **T04 Pagoda.** Parametric five-tier pagoda: plinth and steps, walls with posts and plaster, bracket
  sets, curved upturned roofs with tile ridges, sōrin spire. Proper materials. Keep draw calls low (merge).
  Done when: pagoda close-up scores >= 4 on Shape and Materials.
- [ ] **T05 Pond and water.** Irregular pond carved into the terrain, edge stones, reflective water with
  ripples and fresnel, depth colour, lily pads.
  Done when: pond view shows reflections of the pagoda/sky and a clean shoreline.
- [ ] **T06 Koi.** 5+ koi with procedural bodies and patterns, swimming paths with wiggle (vertex shader or
  bones), visible through the water.
  Done when: koi are recognisable in the pond view and move smoothly.
- [ ] **T07 Bridge, torii, lanterns, path.** Taiko bridge, torii gate, 3+ tōrō lanterns with night
  light (cap real lights; use emissive + bloom + a few point lights), stepping-stone path.
  Done when: torii and pond views show them with correct proportions and materials.
- [ ] **T08 Cherry trees.** Seeded procedural trunks/branches with bark, instanced blossom clusters,
  colour variation, wind sway, petals on the ground.
  Done when: trees look like sakura (not lollipops) in overview and pagoda views.
- [ ] **T09 Vegetation and rocks.** Instanced wind-swaying grass, moss patches, bamboo grove, shrubs,
  ferns/flowers, rocks with moss.
  Done when: no bare ground visible in the overview except paths and gravel; FPS still >= 55.
- [ ] **T10 Zen garden.** Raked gravel bed with rake-line normal/displacement, placed rocks.
  Done when: rake lines are clearly visible in a daylight screenshot.
- [ ] **T11 Petals and fireflies.** Instanced falling petals driven by wind (0-3000), settling on ground
  and water; fireflies at night with glow.
  Done when: petals visible in day views, fireflies in the night view, count follows `petals=`.
- [ ] **T12 Post-processing.** EffectComposer chain: AO, bloom, AA, output/tone map, vignette; `post=0`
  disables it; quality low/high switches resolution scale, shadow map size, grass density.
  Done when: post on/off screenshots differ visibly and FPS >= 55 with post on.
- [ ] **T13 Controls panel.** Everything in project.md "Controls panel", keyboard shortcuts, smooth
  camera tweens between presets, title.
  Done when: a screenshot with `ui=1` shows the panel; each control changes the scene (verify via
  `Runtime.evaluate`-style checks or URL params, document how in the handoff).
- [ ] **T14 Controls verification.** Extend `tools/shot.mjs` (or add `tools/check-controls.mjs`) to drive
  each control programmatically and assert the effect via `__diag` (e.g. petals count, time, preset,
  wireframe, shadows).
  Done when: the check script exits 0 and covers every control.
- [ ] **T15 Realism pass.** Review all views against the rubric, list the three weakest items, fix them,
  repeat until every rubric line is >= 4.
  Done when: rubric scores in the handoff are all >= 4 with a reason for each.
- [ ] **T16 Final review.** Run every acceptance check in project.md, write README.md (what it is, how to
  run, controls, credits), save final screenshots to `docs/shots/` (commit these), map each scene element to
  a screenshot in the handoff.
  Done when: all acceptance checks pass this session; then call `goal_complete`.
