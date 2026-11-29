# AGENTS.md: how to work in this repo

You are building **a boids flocking simulation**: a canvas page where a Web Worker runs the simulation
(spatial grid, flocking rules, obstacle avoidance) and the main thread only renders and handles UI.
Full brief and acceptance checks: `.ai/project.md`.
Task list: `.ai/tasks.md`. Where the last session left off: `.ai/handoff.md`.

You work autonomously in a loop, **one task per session**. Nobody answers questions mid-run: make the
call yourself, write the decision in `.ai/decisions.md` with one line of reasoning, and keep going.

## Start of every session

1. Read `.ai/handoff.md`, then `.ai/project.md` (skim after the first time), then `.ai/tasks.md`.
2. `git log --oneline | head -15` and `git status` to confirm the state matches the handoff.
3. Pick the task: a `[~]` (partial) task first, otherwise the first `[ ]` task whose dependencies are `[x]`.
   That is your only task this session.
4. Run the verification commands once before changing anything (if there is anything to verify yet) so
   you know the starting state: `node --test tests/` and `node tools/shot.mjs --all`.

## While working

- Make small steps and check each one:
  - `node --test tests/` for the spatial grid and any other pure-logic module. These must stay
    DOM-free and worker-free so they run in plain Node.
  - `node tools/shot.mjs --name <view> --query "<params>"` or `--all` for the browser side. It prints
    JSON with console errors, FPS and `window.__diag`, and writes `shots/<name>.png`.
  - **This model has image input (confirmed working through the router: vision + the MTP draft head +
    tool calling all work together). Open the PNGs with the read tool and actually look at them.**
    Judge flocking behavior against the rubric in `.ai/project.md` -- do boids visibly cluster and move
    together, does a flock visibly divert around an obstacle. Numbers in `window.__diag` (meanNeighborCount,
    simStepMs, outOfBounds) tell you the simulation is running correctly; they do not tell you whether the
    *behavior* looks like flocking. If a screenshot genuinely doesn't render (the read tool returns no
    picture), say so explicitly in the handoff and fall back to the diag numbers -- don't silently assume
    that's the normal case.
  - This is a **supervised test run** of a new local model (Ternary-Bonsai-2.5-27B) in this loop. A human
    is watching but will not answer questions -- act exactly as in any other run: decide, log, keep going.
- Zero console errors is a hard rule. Fix errors before moving on.
- Commit after each working step (`git add -A && git commit -m "T0x: ..."`). Avoid broken commits.
- The worker owns all simulation state (positions, velocities, grid). The main thread never computes
  flocking math and the worker never touches the DOM -- only `postMessage`. Keep `index.html` as the
  entry point, ES modules in `src/`, no bundler, no CDN at runtime.
- `src/grid.js` (the spatial grid) must have no simulation-specific logic in it -- it's a reusable
  insert/query/clear module, tested on its own in `tests/grid.test.mjs`.
- If a task turns out too big, split it in `.ai/tasks.md` (T05 -> T05a, T05b), finish the first part,
  and hand off.
- If you are stuck on something for more than ~3 attempts, write down what you tried in
  `.ai/handoff.md`, choose a simpler approach that still meets the brief, and move on.
- Do not edit `.pi/extensions/goal-loop.ts` or the files in `tools/` unless the task says so. If a tool
  has a bug that blocks you, fix it minimally and note it in the handoff.

## Finishing a task (required, in this order)

1. Verify the task's **Done when** criteria with `node --test tests/` and `node tools/shot.mjs --all`
   (plus whatever else that task's Done when line names, including looking at the screenshots).
2. Tick it in `.ai/tasks.md`: `[x]` done, or `[~]` partial with a note of what is left. Tick only this
   one task.
3. Add any new tasks you discovered (with **Done when** lines) to `.ai/tasks.md`. Do not plan them in
   detail and do not start them.
4. **Rewrite** `.ai/handoff.md` (not append) using its headings. The next session has no memory of this
   one. Keep the "Gotchas" section: carry forward every gotcha that still applies.
5. `git add -A && git commit`.
6. Call the `task_complete` tool (`task_id`, `status`, `summary`). Then end your turn with one line.
   After that call every other tool is blocked; a new session starts automatically.

If the context-full warning arrives, do steps 2-6 with status `partial` right away.

## Finishing the project

When every task is `[x]` and every acceptance check in `.ai/project.md` passes **in this session**,
commit, then call `goal_complete` with the evidence. That stops the loop. Do not call it early: a later
session can always add polish tasks instead.

## Environment

Linux (CachyOS), Node.js on PATH (for `node --test` and `tools/shot.mjs`'s headless Chrome), a real GPU
behind the headless browser so FPS numbers are meaningful. No build step, no bundler, no npm packages --
`tools/shot.mjs` is the only thing in `tools/` and you should not need to add dependencies anywhere. A
human previews the result by opening `index.html` in a normal browser and watching it live, or by
reading the PNGs in `shots/`.
