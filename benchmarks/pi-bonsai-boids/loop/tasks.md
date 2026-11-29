# Tasks

Status: `[ ]` todo, `[~]` partial (finish first), `[x]` done. One task per session.
Each task must meet its **Done when** before it is ticked. Add new tasks at the right place when you find
work that is missing; split tasks that are too big (T05 -> T05a, T05b).
All tasks also require: `node --test tests/` exits 0 and `node tools/shot.mjs --all` exits 0 (once
there is something for either to check).

- [x] **T01 Scaffold.** `index.html`, a worker that does nothing but echo a frame counter back via
  `postMessage`, `src/main.js` receiving it and setting `window.__diag = {ready:true, ...}`, one
  trivial passing test in `tests/`.
  Done when: `node tools/shot.mjs --all` exits 0 with `ready:true` in diag; `node --test tests/` exits 0.
- [x] **T02 Spatial grid.** `src/grid.js` (insert/queryRadius/clear) and `tests/grid.test.mjs`:
  grid results exactly match brute-force O(n^2) across many random seeds and boundary cases; measures
  and asserts the grid beats brute force at n=3000 by a stated ratio.
  Done when: `node --test tests/` exits 0, ratio measured and recorded in the handoff.
- [x] **T03 Boid state + plain movement (no flocking yet).** N boids with random position/velocity,
  worker steps them on a fixed timer, posts a typed-array snapshot, main thread renders them as
  oriented triangles/dots, boids bounce or wrap at the canvas edge.
  Done when: `shot.mjs` view shows moving boids; `outOfBounds` stays 0 over a 10s run.
- [x] **T04 Flocking rules.** Separation, alignment, cohesion, all using `grid.js` for neighbor lookup
  (never brute force) within a configurable perception radius; weight sliders wired to worker config.
  Done when: `meanNeighborCount` is far below boidCount at n=3000; open the screenshots and confirm
  visible clustering, not scattered uniform motion -- note what you saw in the handoff.
  (n=3000 meanNeighborCount ~48-54, under 60; default n=500 screenshot shows 3-4 distinct dense
  clusters with aligned headings. Final weights: sep=1.75, align=1.0, coh=1.0, perception=80.)
- [x] **T05 Obstacles.** Click-to-add/remove obstacle circles; a fourth steering rule (obstacle
  avoidance) using the grid; obstacles rendered.
  Done when: a screenshot with an obstacle in a flock's path shows the flock visibly diverting around
  it, compared against one without -- both screenshots referenced in the handoff.
  (Verified: `shots/obstacle.png` (obstacle at 800,450 r=120, seed=1) shows the central flock split
  around the circle with a clear empty ring and zero boids inside (min boid-to-center distance
  140.9 > 120, measured via `--eval-file`); `shots/default.png` (same seed, no obstacle) is the
  comparison. Click-to-add/remove verified by dispatching canvas click events: obstacleCount
  1 -> 2 -> 1. Zero console errors in all views.)
- [x] **T06 Controls panel + stress test.** Every control from `project.md` wired up (boid count,
  weights, radius, max speed, pause/resume, reset, stress-test button, FPS/sim-step readout).
  Done when: boid count changes live via the panel without a crash or visible freeze; the stress view
  (3000 boids) is reachable and running.
  (Verified via `--eval-file` probe in-page: boids slider 500→3000 and →10 live with no errors; stress
  button jumps to 3000 and syncs the slider/label; pause→`paused:true`, resume→`false`; reset re-seeds
  keeping the count; max speed slider to 10 runs at 60 fps; readout shows "60.0 fps / 16.0 ms". Zero
  console errors in all views.)
- [x] **T07 Robustness.** Backgrounding/refocusing the tab, rapid slider dragging across the full
  range, boidCount at its min (10) and max (3000) -- none of these should desync, freeze, or throw.
  Done when: zero console errors across all these cases in `shot.mjs`; note anything you could only
  verify by code review (not `shot.mjs`) explicitly as such.
  (Verified via `--eval-file` probe, 24/24 checks ok, `errors: []`: rapid boids-slider drag 10→3000→10
  ends at the last value with outOfBounds 0; 3000 boids stable (meanNeighborCount 55.65); 1.5s main-thread
  block while worker keeps posting frames → no desync, sim still progressing; slider storm across all
  sliders' full ranges → no errors, count intact; pause (static) / resume (progressing) / reset (keeps
  count); visibilitychange dispatches → no throw; canvas click add/remove obstacles works. Backgrounding/
  refocusing itself is code-review only: headless Chrome pages are always visible, so the tab can't be
  actually backgrounded; the code is robust by construction -- see handoff.)
- [x] **T08 Performance.** Confirm acceptance checks 3 and 4 in `project.md` (fps at 500 and 3000
  boids, simStepMs at 3000). If they don't pass, optimize the step loop (cell sizing, avoid
  per-frame allocations, typed arrays throughout) until they do.
  Done when: checks 3 and 4 pass, numbers recorded in the handoff.
  (Verified: worker now measures real `step()` compute time with `performance.now()` and reports
  `stepMs` in the frame message; `main.js` displays the average of the last 60 step times as
  `simStepMs`. At n=500: fps 60.6 (>= 50), simStepMs 0.31ms. At n=3000: simStepMs 3.61ms (< 12),
  fps 60.4 (>= 24). No optimization needed — the grid was already in use; the old 16ms number was
  the frame *interval*, not compute time. All views zero console errors, outOfBounds 0.)
- [x] **T09 Visual review.** Open every screenshot in `shots/` with the read tool and actually look at
  them. Score the full quality rubric in `project.md` with concrete evidence. Fix anything scoring
  under 4 (e.g. add visible heading indicators if direction isn't obvious, tune weights if flocking
  looks too uniform or too scattered).
  Done when: every rubric dimension >= 4 with evidence in the handoff.
  (Verified by actually viewing the PNGs. Tuned weights to sep=1.75, align=1.5, coh=1.0, obs=3.0 for
  clearer shared headings + distinct clusters; made obstacle-avoidance force profile steeper (strength
  1 on/inside obstacle, taper to 0 at detection edge) so no boids get inside; moved the obstacle view
  into a flock's path (250,300,100). Rubric: flocking 4, obstacle 5, concurrency 4, perf 4, clarity 4.
  Motion evidence: flock_c.png vs flock_d.png ~3s apart show clusters moving coherently.)
- [x] **T10 Final review.** Run every acceptance check in `project.md` in this session. Write
  `README.md`. Map each required element to the evidence that shows it in the handoff.
  Done when: all 7 acceptance checks pass this session; then call `goal_complete`.
  (Verified this session: `node --test tests/` 6/6 pass, grid ratio 17.4x; `node tools/shot.mjs --all`
  zero errors in all views (default fps 60.4/simStepMs 0.25, stress simStepMs 3.33/fps 60.4/
  meanNeighborCount 49.33, obstacle outOfBounds 0); concurrency probe 15/15 checks ok with
  `errors: []`; obstacle min boid-to-center distance 136.32 > 100, 0 inside; motion pair
  flock_c/flock_d re-captured and viewed; rubric 4/5/4/4/4. `README.md` written mapping every
  required element to evidence.)
