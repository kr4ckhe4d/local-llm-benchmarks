"""check-template.py: renders the changed template with Python's jinja2 for a request with plain tools, with a namespaced tool and with none, against the published one. Plain tools: only the two
examples may differ, and must read as name-odds-variants.py's `plain`; the others must not change at all."""
import datetime, json, re, sys
from pathlib import Path
import jinja2
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "agent-eval")); import agent_eval as ae
M = Path("/mnt/fast/radiance-models/huihui-glimmer"); E = jinja2.Environment(trim_blocks=True, lstrip_blocks=True, extensions=["jinja2.ext.loopcontrols"]); E.globals.update(strftime_now=lambda f: datetime.datetime.now().strftime(f), raise_exception=lambda m: (_ for _ in ()).throw(ValueError(m)))
E.filters["tojson"] = lambda x, **k: json.dumps(x, ensure_ascii=False)
old, new = (E.from_string(re.sub(r"\{%-?\s*(end)?generation\s*-?%\}", "", (M / f).read_text())) for f in ("muse15-radiance.jinja", "muse15-radiance-plain-names.jinja")); msg = [{"role": "system", "content": "S"}, {"role": "user", "content": "U"}]
r = lambda t, tools: t.render(messages=msg, tools=tools, add_generation_prompt=True, reasoning_effort="low", bos_token="<|begin_of_text|>")
ns = [{"type": "namespace", "name": "files", "description": "d", "tools": ae.TOOLS[:2]}]
print("no tools: same", r(old, None) == r(new, None)); print("namespaced: same", r(old, ns) == r(new, ns)); a, b = r(old, ae.TOOLS), r(new, ae.TOOLS); head = "`example_tool_name_1.example_function_name_1`)\n\n"; i = a.index(head) + len(head)
print("plain tools: as tested", b == a[:i] + a[i:].replace("example_tool_name_1.", "").replace("example_tool_name_2.", ""), "| dotted examples left after the sentence:", b[i:].count("example_tool_name"))
