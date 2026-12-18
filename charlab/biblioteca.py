"""Biblioteca de personagens do CharLab: a identidade de cada personagem (ficha), as imagens aprovadas para o treino e a
LoRA treinada dele. Cada personagem vive em biblioteca/<slug>/ (ficha.json + dataset/*.png); as LoRAs treinadas saem
do nó nativo SaveLoRA em output/loras/charlab/<slug>_*.safetensors.

A ficha guarda só o que é identidade (aparência, negativo, estilo, paleta, modelos). O resto (roupa, pose, expressão,
enquadramento, nível de roupa) continua vindo do nó CharLab Personagem a cada geração.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "biblioteca"
NENHUM = "nenhum (personagem livre)"
NENHUM_COMP = "nenhum"
CAMPOS_IDENTIDADE = ("aparencia", "negativo", "estilo", "paleta", "modelo", "lora", "forca_lora")
PREFIXO_LORA = "loras/charlab"
PASTAS_PROMPTS = ("CharLab/prompts",)  # dentro de output/


def slug(nome: str) -> str:
    s = re.sub(r"[^\w\-]+", "_", nome.strip().lower()).strip("_")
    return s or "personagem"


def gatilho(nome: str) -> str:
    """Palavra-gatilho da LoRA do personagem (vai no prompt quando ele vem da biblioteca)."""
    return f"charlab_{slug(nome)}"


def nomes() -> list[str]:
    PASTA.mkdir(exist_ok=True)
    return sorted(json.loads(f.read_text(encoding="utf-8"))["nome"] for f in PASTA.glob("*/ficha.json"))


def ficha(nome: str) -> dict:
    arq = PASTA / slug(nome) / "ficha.json"
    if not arq.exists():
        raise RuntimeError(f"CharLab: '{nome}' is not in the library.")
    return json.loads(arq.read_text(encoding="utf-8"))


def guardar_ficha(char: dict) -> Path:
    pasta = PASTA / slug(char["nome"])
    (pasta / "dataset").mkdir(parents=True, exist_ok=True)
    dados = {"nome": char["nome"], **{c: char[c] for c in CAMPOS_IDENTIDADE if c in char}}
    if "forca_lora_base" in char:  # sem o ajuste da resolução fina
        dados["forca_lora"] = char["forca_lora_base"]
    (pasta / "ficha.json").write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    return pasta


def guardar_imagens(nome: str, imagens: list[Image.Image]) -> list[str]:
    pasta = PASTA / slug(nome) / "dataset"
    pasta.mkdir(parents=True, exist_ok=True)
    n = 1 + max((int(f.stem) for f in pasta.glob("*.png") if f.stem.isdigit()), default=0)
    salvos = []
    for i, im in enumerate(imagens):
        arq = pasta / f"{n + i:03d}.png"
        im.convert("RGB").save(arq)
        salvos.append(arq.name)
    return salvos


def imagens(nome: str) -> list[Path]:
    return sorted((PASTA / slug(nome) / "dataset").glob("*.png"))


def lora_treinada(nome: str, saida: Path) -> Path | None:
    """A LoRA mais recente treinada para o personagem (output/loras/charlab/<slug>_*.safetensors)."""
    pasta = saida / PREFIXO_LORA
    achadas = sorted(pasta.glob(f"{slug(nome)}_*.safetensors"), key=lambda f: f.stat().st_mtime)
    return achadas[-1] if achadas else None


def legenda(nome: str) -> str:
    f = ficha(nome)
    return f"{gatilho(nome)}, {f['aparencia']}"


def fichas_salvas(saida: Path) -> dict[str, dict]:
    """Personagens já criados, pelo nome: os da biblioteca e a ficha mais recente de cada nome nos prompts salvos
    (output/CharLab/prompts). A biblioteca vence num nome repetido."""
    achados: dict[str, tuple[float, dict]] = {}
    for pasta in PASTAS_PROMPTS:
        for f in (saida / pasta).glob("*/*.json"):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            f_ = d.get("ficha") or {}
            nome = (f_.get("nome") or d.get("nome") or "").strip()
            if not nome or not f_.get("aparencia"):
                continue
            t = f.stat().st_mtime
            if nome not in achados or t > achados[nome][0]:
                achados[nome] = (t, {"nome": nome, "aparencia": f_["aparencia"], "roupa": f_.get("roupa", "")})
    out = {n: v for n, (_, v) in achados.items()}
    PASTA.mkdir(exist_ok=True)
    for f in PASTA.glob("*/ficha.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        out[d["nome"]] = {"nome": d["nome"], "aparencia": d.get("aparencia", ""), "roupa": d.get("roupa", "")}
    return dict(sorted(out.items(), key=lambda kv: kv[0].lower()))
