"""python tests/test_llm.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cli"))
import llm  # noqa: E402

args = llm.sheet_to_args('Sure!\n```json\n{"name":"-x","appearance":"1girl, adult woman","outfit":"","type":"realistic",'
                         '"shot":"bust","nivel_roupa":0}\n```')
assert args == ["--nome=-x", "--aparencia=1girl, adult woman", "--tipo=realista (foto)", "--enquadramento=busto"], args
for bad in ("no json here", '{"outfit": "dress"}'):
    try:
        llm.sheet_to_args(bad)
        raise AssertionError(bad)
    except ValueError:
        pass
print("ok   test_llm")
