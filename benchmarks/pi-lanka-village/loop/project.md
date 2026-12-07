# Project: Wewai Dagabai, Gamai Pansalai: a Sri Lankan village

## Goal

A single web page (`index.html`, ES modules in `src/`, Three.js r187 vendored) showing **a traditional
Sri Lankan dry-zone village of the kind the saying "wewai dagabai, gamai pansalai" describes: the tank, the
dagoba, the village and the temple, each supporting the others.** A large irrigation tank (wewa) held back by
an earthen bund, a gleaming white dagoba rising above the trees on the far shore, the temple (pansala) beside
it with its bo tree and preaching hall, a village of mud-walled thatched houses below the bund, and green
paddy fields fed by channels from the tank. Hills and dry-zone forest all round, a rock outcrop on the
horizon. Stylised-realistic, not low-poly: smooth terrain, textured surfaces, soft tropical light.

It should feel like a calm evening walk through the village: water buffalo in the shallows, egrets over
the paddy, smoke from a kitchen fire, palm fronds moving in the wind, and at dusk the clay oil lamps (pahana)
lit around the dagoba. On a Poya (full moon) night the dagoba glows white under the moon.

Real-time and smooth: the scene animates by itself, a camera can walk a path through the village, and a
controls panel changes time of day, camera and options. 60 fps on the dev machine.

"Finished" means every element below is present, every acceptance check passes, and every rubric line
scores >= 4 when you look at the screenshots.

## Scene contents (all required)

| Element | What "good" means |
|---|---|
| Land | One procedural heightfield at least 2 km x 2 km: gentle dry-zone plain, the tank basin, low hills behind, one bare granite rock outcrop (inselberg, 60-150 m, rounded, grey with dark streaks) on the horizon. Red-brown laterite earth on paths and bare ground, grass and scrub elsewhere, blended by slope and height. Distant land fades into warm haze. |
| Wewa (tank) | A large reservoir (water surface at least 0.25 km2) held by a long, straight-ish earthen **bund** (wekanda) 6-10 m high with a flat top path and grassy slopes, big trees (kumbuk) along it. Water with ripples and reflections (`Water.js` or a custom shader), lotus or water-lily pads with pink/white flowers in the shallows, a few dead tree trunks standing in the water, reeds at the edge. A stone sluice (bisokotuwa-style outlet) in the bund feeding the main channel. Water level must look plausible against the bund and shore. |
| Ela and paddy (kumbura) | Below the bund, irrigation channels (ela) from the sluice into at least 20 paddy plots: flat, terraced to follow the slope, separated by narrow raised bunds (niyara), with rice in rows (instanced blades) and a sheen of water between them. Mix of young bright-green and ripening yellow-green fields. A small watch hut (pela) on stilts at the edge. |
| Dagoba | A white stupa at least 20 m tall, on the far shore or a rise, visible across the tank: three circular basal terraces (pesa walalu), the bubble or bell-shaped dome (garbha), the square box (hataras kotuwa) on top, the conical spire (kotha) with ring mouldings and a gilded pinnacle. White plaster with subtle weathering, a sand-swept courtyard (maluwa) around it with a low wall, four entrances, flower altars. |
| Pansala (temple) | Beside the dagoba: an image house (budu ge, small rectangular building, white walls, clay-tile hipped roof), an open-sided preaching hall (bana maduwa: columns, two-tier hipped tile roof with upturned eaves), monks' quarters (avasa), and a **bo tree** (large, heart-shaped leaves, wide crown) on a raised platform with a white wall (bodhighara), strung with Buddhist flags. Stone lamp posts, a bell tower or bell on a frame, sand paths. |
| Gama (village) | At least 12 houses near the paddy and the bund, each in a swept earth compound: wattle-and-daub (mud) walls in ochre/red-brown with some whitewashed, thatched roofs of cadjan (woven coconut fronds) or paddy straw, a few with half-round clay tiles, a front verandah (istoppuwa) with posts, small windows, wooden doors. Around them: stick fences (kadulla), a well with a stone or clay rim and a well sweep, a raised paddy store (bissa), clay pots (kalagedi), a cattle shed, a bullock cart, firewood stacks, washing lines. Variety: no two houses identical in size, roof or orientation. |
| Vegetation | Instanced trees, at least 1,500 in total and at least five kinds: coconut palms (at least 200, curved trunks, fronds that move in the wind), arecanut palms, jak and mango (dense dark crowns) in the home gardens, kumbuk along the tank, banana clumps near houses, and dry-zone forest (mixed scrub and trees) covering the hills. Nothing grows in the water, on paths or through buildings. Distant trees cheap (merged low-detail or billboards). |
| Paths | Red laterite footpaths linking the houses, the bund top, the paddy and the temple, worn into the ground, with a small wooden or stone bridge where a path crosses the main channel. |
| Life | Water buffalo (at least 4, simple but recognisable: dark grey, swept-back horns) standing or wallowing in the tank shallows; a flock of white egrets that flies over the paddy in a loop; kitchen smoke rising from at least two houses (sprites or particles); flags fluttering; palms and water moving. People are optional; if added, keep them simple and in white or sarong. |
| Sky and light | Physical sky with sun from time of day, environment lighting from the sky (PMREM, regenerated only when the time changes enough), soft sun shadows, hemisphere fill, warm haze. Morning is soft and misty over the tank, midday bright, dusk orange with long shadows, night deep blue with stars and the moon. `poya=1` gives a full moon high in the sky lighting the white dagoba. |
| Lamps | At dusk and night: clay oil lamps (pahana) with small flames lining the dagoba terraces and the bodhighara wall, lamps in a few house windows, bloom on the flames, flickering light. Optional Vesak lanterns (vesak kudu) toggle. |
| Post-processing | Tone mapping (ACES or AgX), bloom (lamps, sun on water), anti-aliasing (SMAA/FXAA or MSAA), mild vignette; optional AO. Toggle with `post=0`. |

## Cameras

`bund` (default: standing on the tank bund looking across the water to the dagoba and temple, the classic
view), `village` (among the houses at eye height, paddy and bund behind), `paddy` (low over the fields
toward the bund and the sluice), `temple` (in the temple courtyard: dagoba, bo tree, preaching hall),
`drone` (high, slow circle over the whole village), `walk` (eye height, follows a path from the paddy
through the village, up the bund, along it and into the temple courtyard, then loops; `walkpos=0-1` puts it
along the path), `orbit` (free OrbitControls).

## Controls panel (top-left, collapsible)

Time of day (0-24), play/pause day cycle, cycle speed, camera buttons, walk speed, wind strength, toggles
(shadows, post-processing, fog, trees, rice, life, lamps, Vesak lanterns, wireframe), Poya full moon,
quality (low/high), regenerate seed, FPS and draw-call readout. Keyboard: 1-7 cameras, Space pause, N jump
day/night, P Poya, R regenerate. Title in the top right: `Wewai Dagabai, Gamai Pansalai`.

## URL parameters (for testing and the shot tool)

`seed=<int>` (deterministic layout), `time=<0-24>`, `paused=1` (freeze the day cycle, wind, water, animals,
smoke and the walk so screenshots are repeatable), `cam=bund|village|paddy|temple|drone|walk|orbit` (or
`cam=1-7`), `walkpos=<0-1>`, `poya=0|1`, `lanterns=0|1`, `quality=low|high`, `post=0|1`, `ui=0`.

## Test contract: `window.__diag`

After the first rendered frame the page sets and keeps updating:

```js
window.__diag = {
  ready: true, seed, time, cam, quality, poya,
  tankAreaM2,          // water surface area
  bundLengthM, bundHeightM,
  paddyPlots,          // number of paddy plots
  houses,              // number of village houses
  trees, treeKinds, palms,
  dagobaHeightM,
  dagobaOnScreen,      // true if the dagoba's pinnacle projects inside the frame and is not behind the camera
  buffalo, egrets, smokeSources,
  lampsLit,            // number of lit oil lamps (0 by day)
  maxGroundGapM,       // largest |base - terrain| over houses, trees, temple buildings, animals on land
  inWaterCount,        // trees/buildings whose base is below the water surface (must be 0)
  walkPos,             // 0-1 along the walk path
  drawCalls, triangles, geometries, textures,
  frameMs              // average over the last 60 frames
}
```

`tools/shot.mjs` reads it; `tools/views.json` lists the review views.

## Acceptance checks (all must pass for goal_complete)

1. `node tools/shot.mjs --all` exits 0: zero console errors, page errors or failed requests in every view.
2. FPS >= 55 in every view at 1600x900 with `quality=high` (headless caps near 60), and `drawCalls` < 800.
3. Counts: `tankAreaM2` >= 250000, `bundHeightM` >= 6, `paddyPlots` >= 20, `houses` >= 12, `trees` >= 1500
   with `treeKinds` >= 5 and `palms` >= 200, `dagobaHeightM` >= 20, `buffalo` >= 4, `egrets` >= 8,
   `smokeSources` >= 2.
4. Everything sits right: `maxGroundGapM` < 0.15 and `inWaterCount` == 0 at the default seed and two other
   seeds (`tools/check-scene.mjs`, see T15).
5. `dagobaOnScreen` is true in the bund, temple, drone and walk views, and at >= 6 of 10 walk positions
   (`walkpos=0, 0.1, ... 0.9`).
6. Day cycle works: screenshots at time 7, 12, 18.5 and 22 differ as expected (misty morning; bright midday;
   orange dusk with long shadows and the first lamps; night with stars, `lampsLit` >= 40). `poya=1&time=22`
   shows the full moon and a clearly lit white dagoba.
7. Motion works: with `paused` unset, two samples 3 s apart show the walk advancing, the egrets moving and the
   water animating (`tools/check-scene.mjs` asserts this).
8. Every element in "Scene contents" is present and recognisable in at least one review screenshot (list
   which screenshot shows which element in the final handoff).
9. Rubric scores >= 4 on every line, judged by looking at the screenshots.
10. All controls work (checked through URL params and a script that drives the handlers, see T16).
11. Downloaded assets <= 80 MB in total, each listed in `assets/CREDITS.md` with source and licence; the page
    runs from `python3 -m http.server` with no build step.

## Quality rubric (score each 1-5 while looking at screenshots; all must reach >= 4)

- **Tank and water**: reads as a real Sri Lankan wewa: a big still sheet of water with reflections of the
  sky, trees and dagoba, lilies and dead trunks in the shallows, a bund that looks built, not a ridge of
  noise. 5 = could be a postcard of an Anuradhapura-district tank at dusk.
- **Dagoba and temple**: the dagoba's proportions are right (terraces, dome, square box, spire, pinnacle) and
  it is clean white against the sky; the bo tree, its white platform, the flags, the preaching hall and the
  image house are recognisable and correctly coloured. 5 = a Sri Lankan would recognise the temple at once.
- **Village**: houses look hand-built (mud walls, thatch or tiles, verandahs), sit in swept compounds with
  fences, well, pots and gardens, and vary. 5 = no house looks like a box with a lid.
- **Paddy and land**: flat terraced plots with bunds and water between rows, channels that run from the
  sluice, red earth paths, believable terrain. 5 = the paddy could be photographed.
- **Vegetation**: palms look like coconut palms (curved trunk, drooping fronds), jak and mango are dense and
  dark, the forest reads as dry-zone jungle, no lollipops or cones on sticks. 5 = no bare green carpet in
  the foreground.
- **Light, atmosphere and life**: soft tropical light, misty morning, warm dusk, oil lamps that glow at
  night, animals and smoke and wind that make it feel lived in; no pitch-black or blown-out areas; nothing
  jitters, pops or z-fights.

Write the scores into `.ai/handoff.md` each time you review.

## Reference

- Saying: වැවයි දාගැබයි, ගමයි පන්සලයි (wewai dagabai, gamai pansalai): the tank, the dagoba, the village
  and the temple as the four parts of one whole in the dry-zone civilisation of Anuradhapura and
  Polonnaruwa. The tank feeds the paddy and the village, the village supports the temple, the temple guides
  the village and helps keep the tank.
- Dagoba shapes: bubble (bubbulakara, e.g. Ruwanwelisaya), bell (ghantakara, e.g. Thuparamaya). Use one.
  Order bottom to top: pesa walalu (3 rings) -> garbha (dome) -> hataras kotuwa (square box) -> devatha kotuwa
  (cylinder, optional) -> kotha (conical spire with rings) -> kotha karalla (pinnacle, often gilded or a
  crystal). White lime plaster.
- Buddhist flag: six vertical bands left to right: blue, yellow, red, white, orange, and a sixth band of the
  five colours stacked horizontally. Strings of small flags on the bodhighara and courtyard.
- Village house: rectangular, mud on a wooden frame, roof of cadjan or straw (thick, shaggy edge) or
  half-round "sinhala ulu" clay tiles, deep eaves, a raised clay-floored verandah, a separate small kitchen
  hut with smoke. Bissa: a round woven paddy store on stilts with a conical thatch cap.
- Two earlier runs of this loop: `~/code/pi-hill-drive/src/` (`terrain.js` chunked LOD heightfield,
  `sky.js` Sky + PMREM + sun + moon + stars, `sea.js` water, `trees.js` instanced trees, `grass.js` instanced
  grass with wind, `post.js` EffectComposer chain, `ui.js` panel, `cameras.js`) and `~/code/pi-test/src/`
  (`pond.js` still water with reflections, `koi.js` simple animals, `vegetation.js`, `petals.js` particles).
  Read them for working patterns, especially PMREM, water and instancing; write this project's own code.
- Three.js r187 examples worth using: `webgl_shaders_sky` (Sky), `Water.js` / `Reflector`,
  `webgl_geometry_terrain` with `ImprovedNoise` / `SimplexNoise`, `LatheGeometry` (dagoba profile, pots),
  `webgl_instancing_*` (InstancedMesh), `webgl_lod`, `UnrealBloomPass`, `SMAAPass`, `OutputPass`,
  `BufferGeometryUtils.mergeGeometries`, `Points`/sprites for smoke and stars.
- CC0 textures: ambientCG (https://ambientcg.com) or Poly Haven (https://polyhaven.com), 1K-2K JPG maps
  (laterite/red dirt, grass, thatch, plaster, clay tiles, bark, rock). CC0 models are allowed (Poly Haven,
  Kenney, Quaternius) if each is under 5 MB; procedural geometry is fine and usually better here.
