# Tasks

Status: `[ ]` todo, `[~]` partial (finish first), `[x]` done. One task per session.
Each task must meet its **Done when** before it is ticked. Add new tasks at the right place when you find
work that is missing; split tasks that are too big (T05 -> T05a, T05b).
All tasks also require: `node --test tests/` exits 0 and `node tools/shot.mjs --all` exits 0 (once
there is something for either to check).

- [ ] **T01 Scaffold.** `index.html`, a worker that does nothing but echo a frame counter back via
  `postMessage`, `src/main.js` receiving it and setting `window.__diag = {ready:true, ...}`, one
  trivial passing test in `tests/`.
  Done when: `node tools/shot.mjs --all` exits 0 with `ready:true` in diag; `node --test tests/` exits 0.
- [ ] **T02 Spatial grid.** `src/grid.js` (insert/queryRadius/clear) and `tests/grid.test.mjs`:
  grid results exactly match brute-force O(n^2) across many random seeds and boundary cases; measures
  and asserts the grid beats brute force at n=3000 by a stated ratio.
  Done when: `node --test tests/` exits 0, ratio measured and recorded in the handoff.
- [ ] **T03 Boid state + plain movement (no flocking yet).** N boids with random position/velocity,
  worker steps them on a fixed timer, posts a typed-array snapshot, main thread renders them as
  oriented triangles/dots, boids bounce or wrap at the canvas edge.
  Done when: `shot.mjs` view shows moving boids; `outOfBounds` stays 0 over a 10s run.
- [ ] **T04 Flocking rules.** Separation, alignment, cohesion, all using `grid.js` for neighbor lookup
  (never brute force) within a configurable perception radius; weight sliders wired to worker config.
  Done when: `meanNeighborCount` is far below boidCount at n=3000; open the screenshots and confirm
  visible clustering, not scattered uniform motion -- note what you saw in the handoff.
- [ ] **T05 Obstacles.** Click-to-add/remove obstacle circles; a fourth steering rule (obstacle
  avoidance) using the grid; obstacles rendered.
  Done when: a screenshot with an obstacle in a flock's path shows the flock visibly diverting around
  it, compared against one without -- both screenshots referenced in the handoff.
- [ ] **T06 Controls panel + stress test.** Every control from `project.md` wired up (boid count,
  weights, radius, max speed, pause/resume, reset, stress-test button, FPS/sim-step readout).
  Done when: boid count changes live via the panel without a crash or visible freeze; the stress view
  (3000 boids) is reachable and running.
- [ ] **T07 Robustness.** Backgrounding/refocusing the tab, rapid slider dragging across the full
  range, boidCount at its min (10) and max (3000) -- none of these should desync, freeze, or throw.
  Done when: zero console errors across all these cases in `shot.mjs`; note anything you could only
  verify by code review (not `shot.mjs`) explicitly as such.
- [ ] **T08 Performance.** Confirm acceptance checks 3 and 4 in `project.md` (fps at 500 and 3000
  boids, simStepMs at 3000). If they don't pass, optimize the step loop (cell sizing, avoid
  per-frame allocations, typed arrays throughout) until they do.
  Done when: checks 3 and 4 pass, numbers recorded in the handoff.
- [ ] **T09 Visual review.** Open every screenshot in `shots/` with the read tool and actually look at
  them. Score the full quality rubric in `project.md` with concrete evidence. Fix anything scoring
  under 4 (e.g. add visible heading indicators if direction isn't obvious, tune weights if flocking
  looks too uniform or too scattered).
  Done when: every rubric dimension >= 4 with evidence in the handoff.
- [ ] **T10 Final review.** Run every acceptance check in `project.md` in this session. Write
  `README.md`. Map each required element to the evidence that shows it in the handoff.
  Done when: all 7 acceptance checks pass this session; then call `goal_complete`.
