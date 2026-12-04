2026-12-04T13:40:04.443Z
All 11 acceptance checks verified this session (T01-T16 all [x], commit d886163):
1. `node tools/shot.mjs --all` exit 0 — 11 views, 0 console/page errors.
2. FPS 60.3-60.6 in every view at quality=high; drawCalls 114-151 (< 800).
3. trees 5825 (>= 3000), treeKinds 3, roadLengthM 3456.1 (>= 2500).
4+5+6. `node tools/check-route.mjs` PASS exit 0: carRoadOffsetM 0.0000 and wheelGapM <= 0.0001 at all 20 positions; movement 50.4 m/3 s, mean 59.8 km/h vs 60 set (< 20%); wheel rotation 119.69 -> 272.31 rad; lighthouseOnScreen true at >= 14/20 (table printed, PASS line).
7. Day cycle: chase-day (time 10), golden-hour (18.8), night (23) screenshots viewed this session — daylight, warm golden hour with long shadows, night dark blue with stars, red tail lights, headlight pool, beamOn true in both night views.
8. Element->screenshot map in .ai/handoff.md; key PNGs (chase-day, night, night-lighthouse, golden-hour, lighthouse, drone, ui-panel) viewed by eye this session — terrain, road, car, driving, trees, lighthouse, sea, ground cover, sky/light, beam, post-processing and controls panel all recognisable.
9. Rubric: all six lines >= 4, scores and reasons in .ai/handoff.md (T15/T16 sessions, re-judged against screenshots).
10. `node tools/check-controls.mjs` 36/36 PASS exit 0; ui-panel.png shows the panel with title "Coast Road".
11. Zero downloaded assets (all procedural; assets/CREDITS.md lists only vendored Three.js r187 MIT); http.server smoke test: index.html and src/main.js serve 200, no build step.
