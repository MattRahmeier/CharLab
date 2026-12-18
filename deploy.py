"""CharLab installer: check models, install into ComfyUI, package. Standard library only (downloads use curl).
Nothing is downloaded without a yes from the person.

  python deploy.py check    [--comfy DIR]           missing models and optional nodes
  python deploy.py install  [--comfy DIR] [--link]  copy (or link) into DIR/custom_nodes/charlab, then offer downloads
  python deploy.py package  [--out dist]            build dist/CharLab-<version>.zip

DIR = the ComfyUI folder that holds custom_nodes and models. Without --comfy: COMFYUI_DIR, or ComfyUI Desktop.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
NOME = "charlab"
IGNORAR = {"__pycache__", ".git", ".claude", "mockup", "biblioteca", "dist", "tests", ".pytest_cache"}
EXTRAS = [  # third-party nodes (optional): folder in custom_nodes -> what for
    ("ComfyUI-ppm", "AttentionCouple: 2 or more characters in separate regions (optional)"),
    ("ComfyUI_IPAdapter_plus", "ip-adapter mode of the Reference image node (optional)"),
]


def versao() -> str:
    arq = RAIZ / "VERSION"
    return arq.read_text(encoding="utf-8").strip() if arq.exists() else "0"


def achar_comfy(arg: str | None) -> Path:
    desktop = Path(os.environ.get("LOCALAPPDATA", "")) / "Comfy-Desktop" / "ComfyUI-Installs"
    candidatos = [arg] if arg else [os.environ.get("COMFYUI_DIR"), str(desktop / "ComfyUI" / "ComfyUI"),
                                    *map(str, sorted(desktop.glob("*/ComfyUI")))]
    for c in candidatos:
        if c and (Path(c) / "custom_nodes").is_dir():
            return Path(c)
    if not arg and sys.stdin and sys.stdin.isatty():
        c = input("ComfyUI not found. Drag your ComfyUI folder here (the one with custom_nodes) and press Enter: ")
        c = Path(c.strip().strip('"'))
        if (c / "custom_nodes").is_dir():
            return c
    sys.exit("ComfyUI not found (the folder that holds custom_nodes). Use --comfy DIR or set COMFYUI_DIR.")


def modelos():
    spec = importlib.util.spec_from_file_location("cf_models", RAIZ / "charlab" / "models.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.MODELOS


def raizes_modelos(comfy: Path, extras: list[str] | None = None) -> list[Path]:
    """Where ComfyUI looks for models: its own folder, Desktop's ComfyUI-Shared, the base_path entries of
    extra_model_paths.yaml (read by regex, no PyYAML) and --models."""
    raizes = [comfy / "models", *(Path(e) for e in extras or [])]
    if len(comfy.parents) > 2:
        raizes.append(comfy.parents[2] / "ComfyUI-Shared" / "models")
    yaml = comfy / "extra_model_paths.yaml"
    if yaml.exists():
        for base in re.findall(r"base_path:\s*(.+)", yaml.read_text(encoding="utf-8", errors="replace")):
            base = Path(base.strip().strip("'\""))
            raizes += [base / "models", base]
    return [r for r in raizes if r.is_dir()]


def tem_modelo(raizes: list[Path], m: dict) -> bool:
    return any((r / m["pasta"]).is_dir() and any((r / m["pasta"]).rglob(m["arquivo"])) for r in raizes)


def checar(comfy: Path, extras: list[str] | None = None) -> int:
    """Print the state and return how many required models are missing."""
    faltam = 0
    raizes = raizes_modelos(comfy, extras)
    print(f"ComfyUI: {comfy}")
    print("Model folders: " + ", ".join(map(str, raizes)))
    for m in modelos():
        ok = tem_modelo(raizes, m)
        opc = m.get("opcional")
        faltam += (not ok) and not opc
        print(f"  [{'ok' if ok else ('optional' if opc else 'MISSING')}] {m['papel']}: {m['arquivo']}")
        if not ok:
            print(f"        get it at {m['link']} -> models/{m['pasta']}/  (license: {m['licenca']})")
    for pasta, para_que in EXTRAS:
        print(f"  [{'ok' if (comfy / 'custom_nodes' / pasta).is_dir() else 'optional'}] {pasta}: {para_que}")
    print("All set." if not faltam else f"{faltam} required model(s) missing.")
    return faltam


def baixar(comfy: Path, extras: list[str] | None = None, perguntar=input) -> None:
    """Offer to download the missing required models. A partial file is resumed on the next run."""
    raizes = raizes_modelos(comfy, extras)
    faltam = [m for m in modelos() if m.get("url") and not tem_modelo(raizes, m)]
    if not faltam:
        return
    total = sum(m["bytes"] for m in faltam) / 1e9
    print(f"\nMissing: {len(faltam)} model(s), about {total:.1f} GB:")
    for m in faltam:
        print(f"  - {m['arquivo']}  ({m['bytes'] / 1e9:.1f} GB, license: {m['licenca']})\n    {m['link']}")
    if perguntar("Download them now? Downloading means you accept those licenses. [y/N] ").strip().lower() not in ("y", "s"):
        print("Skipped. You can run the installer again at any time.")
        return
    compartilhada = [r for r in raizes if "ComfyUI-Shared" in r.parts]
    raiz = (compartilhada or [comfy / "models"])[0]
    for m in faltam:
        destino = raiz / m["pasta"] / m["arquivo"]
        destino.parent.mkdir(parents=True, exist_ok=True)
        parte = destino.with_name(destino.name + ".part")
        if not (parte.exists() and parte.stat().st_size == m["bytes"]):
            subprocess.run(["curl", "-L", "--fail", "--retry", "3", "-C", "-", "-o", str(parte), m["url"]])
        if not parte.exists() or parte.stat().st_size != m["bytes"]:
            print(f"Download of {m['arquivo']} did not finish. Run the installer again to resume.")
            return
        parte.replace(destino)
        print(f"Saved {destino}")


def arquivos():
    for p in sorted(RAIZ.rglob("*")):
        rel = p.relative_to(RAIZ)
        if p.is_file() and not (set(rel.parts) & IGNORAR) and p.suffix != ".pyc":
            yield p, rel


def instalar(comfy: Path, ligar: bool, extras: list[str] | None = None) -> None:
    destino = comfy / "custom_nodes" / NOME
    if destino.resolve() == RAIZ:
        print(f"Already installed at {destino}.")
        checar(comfy, extras)
        return
    if destino.is_symlink() or destino.exists():
        antigo = destino.with_name(f"{NOME}.old.disabled")  # ComfyUI skips *.disabled folders
        if antigo.exists():
            sys.exit(f"{antigo} already exists; delete or move it and run again.")
        destino.rename(antigo)  # nothing is deleted
        print(f"The previous version is at {antigo}")
    if ligar:
        if os.name == "nt":  # junction: no admin rights needed
            subprocess.run(["cmd", "/c", "mklink", "/J", str(destino), str(RAIZ)], check=True, capture_output=True)
        else:
            destino.symlink_to(RAIZ, target_is_directory=True)
        print(f"Linked: {destino} -> {RAIZ}")
    else:
        for origem, rel in arquivos():
            (destino / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origem, destino / rel)
        print(f"Copied to {destino}")
    checar(comfy, extras)


def empacotar(saida: Path) -> Path:
    saida.mkdir(parents=True, exist_ok=True)
    zip_ = saida / f"CharLab-{versao()}.zip"
    with zipfile.ZipFile(zip_, "w", zipfile.ZIP_DEFLATED) as z:
        for origem, rel in arquivos():
            z.write(origem, f"{NOME}/{rel.as_posix()}")
    print(f"Package: {zip_} ({zip_.stat().st_size // 1024} KB). Extract it and double-click 'Install CharLab.bat'.")
    return zip_


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for nome in ("check", "install"):
        p = sub.add_parser(nome)
        p.add_argument("--comfy")
        p.add_argument("--models", action="append", help="extra model folder (repeatable)")
    sub.choices["install"].add_argument("--link", action="store_true", help="link instead of copy (for development)")
    sub.add_parser("package").add_argument("--out", default="dist")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        return 1 if checar(achar_comfy(a.comfy), a.models) else 0
    if a.cmd == "install":
        comfy = achar_comfy(a.comfy)
        instalar(comfy, a.link, a.models)
        if sys.stdin and sys.stdin.isatty():
            baixar(comfy, a.models)
        print("\nDone. Restart ComfyUI, then open the CharLab tab in the left sidebar.")
    else:
        empacotar(Path(a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
