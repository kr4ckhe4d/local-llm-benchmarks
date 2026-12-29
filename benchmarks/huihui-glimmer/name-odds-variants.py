"""name-odds-variants.py: name-odds.py's prompts with the template's dotted examples changed, as the chat template would write them when no tool has a namespace. Run with a Python that has `tokenizers`.
plain: the two examples use a bare name; plain-short: and the sentence that explains the dotted form is gone."""
import json
from pathlib import Path
from tokenizers import Tokenizer
D = Path(__file__).resolve().parent / "radiance"; T = Tokenizer.from_file(str(Path.home() / "hf-src/glimmer-1.5-meta/tokenizer.json")); X = json.loads((D / "name-odds-prompts.json").read_text())
enc = lambda t: T.encode(t, add_special_tokens=False).ids
txt = [T.decode(x["tokens"], skip_special_tokens=False) for x in X]; assert all(enc(t) == x["tokens"] for t, x in zip(txt, X)), "round trip"
S = "(If the tool namespace is not specified, invoke the function directly as `example_function_name_1` rather than `example_tool_name_1.example_function_name_1`)\n\n"
def plain(t):
    head, tail = t.split(S); 
    for i in "12": assert tail.count(f"example_tool_name_{i}.example_function_name_{i}") == 2; tail = tail.replace(f"example_tool_name_{i}.example_function_name_{i}", f"example_function_name_{i}")
    return head, tail
for name, f in (("plain", lambda t: S.join(plain(t))), ("plain-short", lambda t: "\n".join(plain(t)))):
    (D / f"name-odds-prompts-{name}.json").write_text(json.dumps([{**x, "tokens": enc(f(t))} for x, t in zip(X, txt)])); print(name, "written;", f(txt[0])[f(txt[0]).find("Here are examples"):][:620].replace("\n", "\\n"))
