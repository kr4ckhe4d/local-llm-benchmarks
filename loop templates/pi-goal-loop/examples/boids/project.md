# Project: boids flocking simulator

## Goal

A single web page (`index.html`, ES modules in `src/`, canvas 2D, no bundler, no CDN) showing a
real-time **boids flocking simulation**: separation, alignment and cohesion (Craig Reynolds' three
rules) plus obstacle avoidance, with hundreds to thousands of boids. The simulation runs entirely in a
dedicated **Web Worker** -- it owns all boid state, steps it on a fixed timer, and finds each boid's
neighbors through a **spatial grid**, not a brute-force scan of every other boid. The main thread only
renders what the worker sends it and handles UI input; it never computes flocking math.

"Finished" means: the acceptance checks below all pass, the spatial grid is demonstrably faster than
brute force (not just assumed), the simulation stays responsive (no stutter/freeze) when boid count or
obstacles change live, and the on-screen result actually looks like flocking when you look at it -- not
just a number saying so.

This run exists to test whether a new local model (Ternary-Bonsai-2.5-27B, served via the llama.cpp
router, now with vision enabled) can drive this loop on a harder task than the first supervised run
(`mdtable`): real concurrency (worker/main-thread message protocol), an algorithm with a correctness
property that's easy to get subtly wrong (grid neighbor queries must exactly match brute force), and
genuine visual judgment this model can make that the previous one (Qwen3.8-27B, text-only) couldn't.
Build it for real regardless -- a sloppy build would be a false negative about the model.

## Required contents

| Element | What "good" means |
|---|---|
| `src/grid.js` | A reusable spatial grid: `insert(point)`, `queryRadius(x, y, r)`, `clear()`/rebuild per step. No simulation-specific logic (no boid, no flocking-rule knowledge) -- it only knows about 2D points in a bounded area. |
| `tests/grid.test.mjs` | `node --test`-based: for many random point sets and query radii, the grid's `queryRadius` result set exactly matches a brute-force O(n^2) scan (same points, order-independent). Includes boundary cases (points exactly on a cell edge, a query radius spanning several cells). Also measures and asserts the grid is asymptotically faster than brute force at n=3000. |
| `src/worker.js` | Owns the full boid array (position, velocity, heading) as typed arrays. Each fixed-timestep tick: rebuilds the grid, computes separation/alignment/cohesion/obstacle-avoidance per boid using only grid-returned neighbors within the perception radius, integrates position/velocity, bounces or wraps boids at the canvas bounds. Posts a compact snapshot back to the main thread (a transferable `Float32Array`, not JSON, once boid count gets large) plus the diag fields below. |
| `src/main.js` + `src/render.js` | Receives worker snapshots via `postMessage`, renders boids (small triangles or dots, oriented along their heading) and obstacles on a `<canvas>`, drives the render loop with `requestAnimationFrame`, forwards UI changes (sliders, clicks) to the worker, never touches simulation state itself. |
| Controls panel | Boid count slider (10-3000), weight sliders (separation, alignment, cohesion, obstacle avoidance), perception radius, max speed, click-to-add obstacle / click-existing-obstacle-to-remove, pause/resume, reset, a "stress test" button that jumps boid count to 3000 live, and an FPS + sim-step-time readout. |

## Interfaces / test contract

Two separate verification tools, both must pass:

1. **`node --test tests/`**: pure-logic correctness (the spatial grid). No DOM, no worker, no browser --
   plain Node. Reports pass/fail counts and exits non-zero on any failure.
2. **`node tools/shot.mjs`** (headless Chrome on the real GPU): drives the page and reads
   `window.__diag`, which the page must set after the first rendered frame and keep updating:
   ```js
   window.__diag = { ready: true, boidCount, obstacleCount, paused, fps /* avg over last 60 frames */,
                      simStepMs /* avg worker tick time */, outOfBounds /* boids currently outside the
                      canvas bounds */, meanNeighborCount /* avg neighbors returned per boid last tick */ }
   ```
   `tools/shot.mjs` also reports console errors, page errors and a screenshot PNG per view in `shots/`.

## URL parameters (for testing and the shot tool)

`seed=<int>` (deterministic initial positions), `boids=<n>`, `obstacles=<csv of x,y,r>`, `paused=1`
(freeze on load, for stable screenshots), `ui=0` (hide the panel for clean screenshots).

## Acceptance checks (all must pass for goal_complete)

1. `node --test tests/` exits 0: grid-vs-brute-force results match exactly across every random seed and
   boundary case tested, and the grid's measured query time at n=3000 is asserted faster than brute
   force by a stated ratio (pick a conservative threshold your measurements clear by a comfortable
   margin, and say in the handoff what ratio you actually measured).
2. `node tools/shot.mjs --all` exits 0: zero console errors, page errors or failed requests in every view.
3. At `boids=500` (default view, 1600x900, unpaused, 10s warmup): `fps >= 50`.
4. At `boids=3000` (stress view): `simStepMs` average stays under 12ms, and `fps >= 24` -- this is the
   number that proves the spatial grid is actually in use; brute force at n=3000 would not clear it.
5. At `boids=3000`: `meanNeighborCount` is far below 3000 (say, under 60 at the default perception
   radius) -- proves neighbor lookups are actually localized through the grid, not scanning everyone.
6. `outOfBounds` stays `0` throughout a 10-second run in every view (boids wrap/bounce correctly;
   obstacle avoidance never ejects a boid off-canvas).
7. The quality rubric below: every dimension >= 4, scored with concrete evidence (which screenshots,
   which numbers) in the handoff -- not asserted without evidence.

## Quality rubric (score each 1-5; all must reach >= 4)

- **Emergent flocking behavior**: in the screenshots, boids visibly form moving clusters with shared
  heading -- not a uniform scattered cloud, not one frozen blob. A 5: point to at least two distinct
  flock clusters in a screenshot, each with boids' heading indicators pointing roughly the same
  direction; compare two screenshots of the same view ~1 second apart and show the clusters have moved
  coherently, not just jittered in place. Separation visibly keeps individuals from overlapping.
- **Obstacle avoidance that's visible, not just assumed**: place an obstacle directly in a flock's path;
  compare a screenshot with the obstacle against one without. A 5: the flock visibly bends around the
  obstacle in the "with" screenshot, no boids sit on top of or inside it.
- **Correctness under concurrency**: dragging the boid-count slider across its full range live doesn't
  freeze the page or desync the render (test by driving the slider via `shot.mjs --eval` if possible,
  or reasoned code review if not, noted explicitly as such in the handoff). Backgrounding and
  refocusing the tab doesn't crash the worker or leave the simulation permanently paused.
- **Performance architecture**: acceptance checks 1 and 4 both pass with margin, not just barely.
- **Code clarity**: no function over ~40 lines; `grid.js` has zero flocking-specific code; the worker
  never touches the DOM and `render.js`/`main.js` never compute flocking math; no dead code.

Write the scores into `.ai/handoff.md` each time you review (at minimum: any review task and the final
review), and say explicitly if a score is stats-only because a screenshot didn't render.

## Reference

- Boids / flocking: Craig Reynolds' three steering rules -- separation (avoid crowding nearby boids),
  alignment (steer toward the average heading of nearby boids), cohesion (steer toward the average
  position of nearby boids) -- plus a fourth rule here, obstacle avoidance (steer away from nearby
  obstacle circles). All four apply only to boids found via the spatial grid's neighbor query, not a
  brute-force scan.
- Spatial grid: divide the canvas into uniform cells sized around the perception radius; each boid is
  inserted into the cell its position falls in; a radius query checks only the boid's own cell and its
  immediate neighbors, not the whole array.
- `tools/shot.mjs`'s own `--help` documents its flags (`--name`, `--query`, `--all`, `--eval`,
  `--eval-file`, `--wait`, `--fps-ms`). No other local prior art for this exact project -- it's a
  from-scratch build, same spirit as `mdtable` (the first supervised run) but with real concurrency,
  an algorithm that can be subtly wrong in a way automated tests catch, and genuine visual judgment.
