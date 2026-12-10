# AGENTS.md: how to work in this repo

You are building **a cinematic, photorealistic real-time 3D diorama of a fully operational miniature international airport, shown as a floating rectangular cutaway island against a dark background, at sunset with a daylight toggle**. Full brief and acceptance checks: `.ai/project.md`.
Task list: `.ai/tasks.md`. Where the last session left off: `.ai/handoff.md`.

You work autonomously in a loop, **one task per session**. Nobody answers questions mid-run: make the
call yourself, write the decision in `.ai/decisions.md` with one line of reasoning, and keep going.

## Start of every session

1. Read `.ai/handoff.md`, then `.ai/project.md` (skim after the first time), then `.ai/tasks.md`.
2. `git log --oneline | head -15` and `git status` to confirm the state matches the handoff.
3. Pick the task: a `[~]` (partial) task first, otherwise the first `[ ]` task whose dependencies are `[x]`.
   That is your only task this session.
4. Run the verification command once before changing anything (if there is anything to verify yet) so
   you know the starting state:
   `node tools/shot.mjs --all`

## While working

- Make small steps and check each one: `node tools/shot.mjs --name <view> --query "<params>"` or `--all`.
  It prints JSON with console errors, FPS, image stats and `window.__diag`, and writes `shots/<name>.png`.
  **Open the PNGs with the read tool and look at them.** Judge them against the rubric in `.ai/project.md`;
  numbers alone do not tell you whether it looks good. For in-page probes (what sits on the ground, where a
  plane is, what is on screen) use `--eval "<expr>"` or `--eval-file probe.js` instead of writing a new tool.
  If your model cannot read images (the read tool returns no picture), use the `image` stats in the JSON and
  be strict: the background is meant to be dark, so judge exposure on the island, not the frame:
  `brightPct` > 8 means blown highlights; `edgePct` < 6 means flat, detail-free surfaces; `colours4bit` < 300
  means flat shading; `huesPct` should show warm orange/amber at sunset and neutral greys, greens and blue
  sky light by day. Say in the handoff that the review was stats-only.
- Zero console errors is a hard rule: fix errors before moving on. FPS >= 55 in every view (headless caps
  near 60), `drawCalls` < 900. When you change one system, check the other views too: a lighting change can
  blow out the daylight view, a new building can block the hero camera, a slab change can cut through the
  underground cutaway.
- It must read as a **miniature**: a crisp-edged rectangular slab floating in a dark void, seen from a
  three-quarter overhead angle, with a tilt-shift depth of field, fine detail everywhere and real-world
  proportions inside it (a 747-class jet really is ~70 m long against a ~3 km runway, scaled together).
  Photorealism comes from materials and light (PBR, roughness variation, decals, wear, soft shadows, AO,
  bloom on lights), not from loading big models.
- No real airline names, logos or liveries and no real airport codes: invent the airline brands and the
  airport name (see `.ai/project.md`). Aircraft are generic types, not branded copies of a specific model.
- Commit after each working step (`git add -A && git commit -m "T0x: ..."`). Avoid broken commits.
- Keep `index.html` as the entry point. Code lives in `src/` as ES modules, one file per system
  (`island.js`, `sky.js`, `runways.js`, `markings.js`, `terminal.js`, `tower.js`, `aircraft.js`,
  `traffic.js`, `vehicles.js`, `landside.js`, `underground.js`, `lights.js`, `cameras.js`, `post.js`,
  `ui.js`, ...). Three.js is vendored in `vendor/three/` (no CDN at runtime, no build step, no bundler).
  Downloaded assets go in `assets/` and are listed in `assets/CREDITS.md`.
- If a task turns out too big, split it in `.ai/tasks.md` (T05 -> T05a, T05b), finish the first part,
  and hand off.
- If you are stuck on something for more than ~3 attempts, write down what you tried in
  `.ai/handoff.md`, choose a simpler approach that still meets the brief, and move on.
- Do not edit `.pi/extensions/goal-loop.ts` or the files in `tools/` unless the task says so (T15 and T16
  add new check scripts there). If a tool has a bug that blocks you, fix it minimally and note it in the
  handoff.

## Finishing a task (required, in this order)

1. Verify the task's **Done when** criteria with `node tools/shot.mjs --all`.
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

- Linux (CachyOS), Node 26, `google-chrome-stable` 158. Headless Chrome renders on a real AMD RDNA4 GPU,
  so FPS from `shot.mjs` is meaningful (headless rAF caps near 60). The same GPUs also run the language
  model that drives you, so do not leave background browsers or servers running between checks.
- Network is available for one-off downloads (`npm pack`, CC0 textures, CC0 HDRIs, CC0 models). Record every
  downloaded asset in `assets/CREDITS.md` (source URL + licence). Only CC0 or similarly free licences.
- Three earlier runs of this loop built working Three.js r187 scenes; read them for patterns, do not edit
  them: `~/code/pi-lanka-village/src/` (sky + PMREM + sun/moon, Water.js, instancing, lamps with bloom,
  cameras, post chain, UI, and `tools/check-scene.mjs` / `tools/check-controls.mjs`),
  `~/code/pi-hill-drive/src/` (a vehicle following a spline path, chunked terrain, post) and
  `~/code/pi-test/src/` (a small self-contained island scene).
- A human previews the result with `python3 -m http.server 8000` in this folder and http://localhost:8000/,
  or by reading the PNGs in `shots/` and `docs/shots/`.
