"""Ask any LLM (local or not) to fill the character sheet, then generate with CharLab.

Works with any OpenAI-compatible endpoint (Ollama, LM Studio, llama.cpp, vLLM). The model needs no tool support:
it only answers with JSON. Extra arguments go to charlab_cli.py.

  python cli/llm.py "a tired witch with silver hair" --model llama3.1
  python cli/llm.py "a knight" --api http://127.0.0.1:1234/v1 --model local-model --variacoes 3 --saida out
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

SYSTEM = """You fill a character sheet for an image generator. Reply with ONE JSON object and nothing else:
{"name": "short name", "appearance": "...", "outfit": "...", "pose": "...", "avoid": "...",
 "type": "sprite" | "anime" | "realistic", "shot": "full body" | "bust"}
Rules: appearance, outfit, pose and avoid are short English comma-separated tags.
appearance = 1girl or 1boy, adult woman or adult man, body, skin, hair, eyes, face.
outfit = top to bottom, color before each piece. pose may include the facial expression.
Only adult characters. Never write ages under 18 or childlike traits. Use "" when unsure."""

TEXT = {"name": "nome", "appearance": "aparencia", "outfit": "roupa", "pose": "pose", "avoid": "negativo"}
TYPE = {"sprite": "sprite (pixel art)", "anime": "anime", "realistic": "realista (foto)"}
SHOT = {"full body": "corpo inteiro", "bust": "busto"}


def sheet_to_args(reply: str) -> list[str]:
    """Turn the model's reply into charlab_cli arguments. Unknown keys and values are ignored."""
    m = re.search(r"\{.*\}", reply, re.S)  # models often wrap JSON in prose or ``` fences
    if not m:
        raise ValueError("the model did not answer with JSON:\n" + reply[:500])
    d = json.loads(m.group(0))
    args = [f"--{flag}={d[k].strip()}" for k, flag in TEXT.items() if isinstance(d.get(k), str) and d[k].strip()]
    if not any(a.startswith("--aparencia=") for a in args):
        raise ValueError("the model left 'appearance' empty:\n" + reply[:500])
    if d.get("type") in TYPE:
        args.append(f"--tipo={TYPE[d['type']]}")
    if d.get("shot") in SHOT:
        args.append(f"--enquadramento={SHOT[d['shot']]}")
    return args


def ask(api: str, model: str, description: str, key: str) -> str:
    body = {"model": model, "temperature": 0.4,
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": description}]}
    req = urllib.request.Request(api.rstrip("/") + "/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())["choices"][0]["message"]["content"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("description", help="the character, in your own words")
    ap.add_argument("--model", required=True, help="model name, as your server lists it")
    ap.add_argument("--api", default="http://127.0.0.1:11434/v1", help="default: Ollama")
    ap.add_argument("--dry-run", action="store_true", help="show the sheet, generate nothing")
    a, extra = ap.parse_known_args()
    try:
        args = sheet_to_args(ask(a.api, a.model, a.description, os.environ.get("LLM_API_KEY", "none")))
    except (OSError, ValueError, KeyError) as e:
        sys.exit(f"Could not get a sheet from {a.api}: {e}")
    print("\n".join(args), flush=True)
    if a.dry_run:
        return
    mode = "busto" if "--enquadramento=busto" in args else "criar"
    cli = Path(__file__).resolve().parent / "charlab_cli.py"
    sys.exit(subprocess.run([sys.executable, str(cli), mode, *args, *extra]).returncode)


if __name__ == "__main__":
    main()
