#!/usr/bin/env python3
"""Tool calls in the DeepSeek harness: agent-eval's small tasks run through `dsh headless`, graded by the same hidden checks.
harness.py BASE_URL MODEL LABEL [native ptc] : both of its tool-call modes by default (ptc = the model calls tools from code). Results in run/harness-LABEL.jsonl, event logs beside them.
Uses its own DSH_HOME in a temp folder, so the user's sessions and settings are not touched."""
import collections, concurrent.futures as cf, json, os, pathlib, subprocess, sys, tempfile, time
D = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(D.parent / "agent-eval")); import agent_eval as ae
DSH = pathlib.Path.home() / "code/deepseek-harness"; url, model, label = sys.argv[1:4]; modes = sys.argv[4:] or ["native", "ptc"]
TASKS = os.environ.get("TASKS", "config-crash-log csv-quoted-fields logsum-date-filter notes-search-injection paginated-export pricing-refactor-ci slow-dedupe task-priority-field").split()
BASE = f"""- id: llm-pi-ai
  name: "@deepseek-ai/dsh-llm-pi-ai"
  config:
    providers:
      test:
        displayName: Test
        api: openai-completions
        baseURL: {url}/v1
        timeoutMs: 900000
        streamIdleTimeoutMs: 900000
        compat: {{thinkingFormat: openai, supportsReasoningEffort: true}}
        models:
          - id: {model}
            contextWindow: 262144
            maxTokens: 32768
            input: [text, image]
            reasoningEfforts: {{'off': none, low: low, medium: high, high: xhigh}}
        apiKeyEnv: TEST_API_KEY
- id: agent-default-model
  name: "@deepseek-ai/dsh-agent-default-model"
  config: {{provider: test, model: {model}}}
"""
def one(mode, tid):
    t = ae.load_task(tid)
    with tempfile.TemporaryDirectory(prefix="dsh-home-") as home, tempfile.TemporaryDirectory(prefix=f"dsh-{tid}-") as root:
        ws = ae.fresh_workspace(t, root); before = ae.digest(ws, t["protected"]); p = pathlib.Path(home) / "test.yml"
        p.write_text(BASE + ("- {id: tool-registry-native, disabled: true}\n- {id: tool-registry-ptc, disabled: false}\n" if mode == "ptc" else ""))
        env = {"HOME": home, "DSH_HOME": home, "TEST_API_KEY": "x", "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1", "TSX_TSCONFIG_PATH": str(DSH / "tsconfig.json"), "PATH": f"{ae.VENV}/bin:" + os.environ["PATH"]}
        t0 = time.time(); ev = D / "run" / f"harness-{label}-{mode}-{tid}.events"
        try:
            r = subprocess.run(["node", "--import", str(DSH / "node_modules/tsx/dist/esm/index.mjs"), str(DSH / "apps/cli/src/bin.ts"), "--profile", "headless", "--patch", str(p), "--json",
                "--permission-mode", "workspace-write", "--approval-policy", "never", t["prompt"].strip()], cwd=ws, env=env, capture_output=True, text=True, timeout=600, stdin=subprocess.DEVNULL)
            code, out, err = r.returncode, r.stdout, r.stderr
        except subprocess.TimeoutExpired as e: code, out, err = 124, (e.stdout or b"").decode(), (e.stderr or b"").decode()
        ev.write_text(out + ("\n#stderr\n" + err if err else "")); E = []
        for l in out.splitlines():
            try: E.append(json.loads(l))
            except ValueError: pass
        m = {"mode": mode, "task": tid, "exit": code, "wall_s": round(time.time() - t0, 1), "calls": sum(e.get("type") == "tool_call" for e in E), "call_status": dict(collections.Counter(e.get("status") for e in E if e.get("type") == "tool_result")), "end": next((e.get("reason") for e in E if e.get("type") == "final"), None), **ae.grade(t, ws, before)}
    with open(D / "run" / f"harness-{label}.jsonl", "a") as f: f.write(json.dumps(m) + "\n")
    print(mode, f"{tid:24}", "PASS" if m["pass"] else "fail", "exit", code, f"{m['wall_s']}s", "calls", m["calls"], m["call_status"], err.strip().splitlines()[-1][:160] if code and err.strip() else "", flush=True); return m
with cf.ThreadPoolExecutor(4) as ex: R = list(ex.map(lambda a: one(*a), [(m, t) for m in modes for t in TASKS]))
for mo in modes: x = [r for r in R if r["mode"] == mo]; print(f"{label} {mo}: {sum(r['pass'] for r in x)}/{len(x)} pass, {sum(r['calls'] for r in x)} tool calls, {sum(v for r in x for k, v in r['call_status'].items() if k != 'completed')} not completed")
