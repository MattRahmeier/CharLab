"""SFW edition checks (tools/make_sfw.py). In the adult repository SFW is off and this does nothing."""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]
import stubs  # noqa: E402

stubs.instalar()
from charlab import nodes, seguranca  # noqa: E402

if seguranca.SFW:
    todos = nodes.CharLabPersonagem.INPUT_TYPES()["required"] if hasattr(nodes, "CharLabPersonagem") else \
        nodes.NODE_CLASS_MAPPINGS["CharLabPersonagem"].INPUT_TYPES()["required"]
    assert todos["nivel_roupa"][1]["min"] == 2
    assert not [a for a in json.loads((RAIZ / "presets.json").read_text(encoding="utf-8"))["acoes"].values()
                if isinstance(a, dict) and a.get("explicito")]
    for no in nodes.NODE_CLASS_MAPPINGS.values():
        no.INPUT_TYPES()
    positivo, negativo = seguranca.blindar("1girl, adult woman", "")
    assert "nsfw" in negativo
    try:
        seguranca.conferir({"aparencia": "nude woman"}, 4)
        raise AssertionError("explicit text accepted")
    except ValueError:
        pass
    seguranca.conferir({"aparencia": "adult woman, menu, document"}, 4)  # "nu" inside a word is fine
    for wf in (RAIZ / "example_workflows").glob("*.json"):
        for n in json.loads(wf.read_text(encoding="utf-8"))["nodes"]:
            if n["type"] in ("CharLabRoupa", "CharLabPersonagem"):
                assert len(n["widgets_values"]) == len(nodes.NODE_CLASS_MAPPINGS[n["type"]].INPUT_TYPES()["required"]), wf.name
print("ok   test_sfw")
