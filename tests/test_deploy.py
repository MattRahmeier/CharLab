"""Testes do deploy.py e dos locales: python tests/test_deploy.py"""
from __future__ import annotations

import json
import sys
import tempfile
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import deploy  # noqa: E402


def test_pacote_sem_lixo() -> None:
    with tempfile.TemporaryDirectory() as t:
        with zipfile.ZipFile(deploy.empacotar(Path(t))) as z:
            nomes = z.namelist()
    assert "charlab/presets.json" in nomes and "charlab/__init__.py" in nomes
    assert not [n for n in nomes if any(x in n for x in ("mockup/", "biblioteca/", ".claude/", "__pycache__", ".pyc"))]


def test_check_conta_modelos_que_faltam() -> None:
    with tempfile.TemporaryDirectory() as t:
        comfy = Path(t)
        (comfy / "custom_nodes").mkdir()
        obrigatorios = [m for m in deploy.modelos() if not m.get("opcional")]
        assert deploy.checar(comfy) == len(obrigatorios)
        m = obrigatorios[0]
        (comfy / "models" / m["pasta"] / "sub").mkdir(parents=True)  # o ComfyUI lê subpastas
        (comfy / "models" / m["pasta"] / "sub" / m["arquivo"]).write_bytes(b"x")
        assert deploy.checar(comfy) == len(obrigatorios) - 1


def test_instalar_guarda_a_versao_anterior() -> None:
    with tempfile.TemporaryDirectory() as t:
        comfy = Path(t)
        (comfy / "custom_nodes" / "charlab").mkdir(parents=True)
        (comfy / "custom_nodes" / "charlab" / "velho.txt").write_text("v")
        deploy.instalar(comfy, ligar=False)
        assert (comfy / "custom_nodes" / "charlab.old.disabled" / "velho.txt").exists()
        assert (comfy / "custom_nodes" / "charlab" / "presets.json").exists()


def test_baixar_so_com_sim() -> None:
    with tempfile.TemporaryDirectory() as t:
        comfy = Path(t)
        (comfy / "custom_nodes").mkdir()
        chamadas, real = [], deploy.subprocess.run
        deploy.subprocess.run = lambda cmd, **k: chamadas.append(cmd)
        try:
            deploy.baixar(comfy, perguntar=lambda _: "")
            assert not chamadas
            deploy.baixar(comfy, perguntar=lambda _: "y")
            assert chamadas and chamadas[0][0] == "curl" and chamadas[0][-1].startswith("https://")
        finally:
            deploy.subprocess.run = real


def test_locale_en_cobre_a_cadeia() -> None:
    defs = json.loads((RAIZ / "locales" / "en" / "main.json").read_text(encoding="utf-8"))["nodeDefs"]
    for k in ("CharLabCorpo", "CharLabRoupa", "CharLabPose", "CharLabCamera", "CharLabEstilo"):
        assert defs[k]["display_name"] and defs[k]["inputs"], k


if __name__ == "__main__":
    falhas = 0
    for nome, f in list(globals().items()):
        if nome.startswith("test_"):
            try:
                f()
                print("ok  ", nome)
            except Exception as e:  # noqa: BLE001
                falhas += 1
                print("FALHOU", nome, repr(e))
    sys.exit(1 if falhas else 0)
