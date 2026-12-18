"""Modelos que o CharLab usa por padrão. Os nós nunca baixam nada; o instalador só baixa se a pessoa confirmar."""
from __future__ import annotations

MODELOS = [
    {
        "papel": "drawing model (checkpoint)",
        "arquivo": "animagine-xl-4.0-opt.safetensors",
        "url": "https://huggingface.co/cagliostrolab/animagine-xl-4.0/resolve/main/animagine-xl-4.0-opt.safetensors",
        "bytes": 6938350040,
        "pasta": "checkpoints",
        "link": "https://huggingface.co/cagliostrolab/animagine-xl-4.0",
        "licenca": "CreativeML OpenRAIL++-M (commercial use allowed, with the license use restrictions)",
    },
    {
        "papel": "pixel-art LoRA",
        "arquivo": "pixel-art-xl.safetensors",
        "url": "https://huggingface.co/nerijs/pixel-art-xl/resolve/main/pixel-art-xl.safetensors",
        "bytes": 170543052,
        "pasta": "loras",
        "link": "https://huggingface.co/nerijs/pixel-art-xl",
        "licenca": "CreativeML OpenRAIL-M",
    },
    {
        "papel": "background remover",
        "arquivo": "birefnet.safetensors",
        "url": "https://huggingface.co/Comfy-Org/BiRefNet/resolve/main/background_removal/birefnet.safetensors",
        "bytes": 444473596,
        "pasta": "background_removal",
        "link": "https://huggingface.co/Comfy-Org/BiRefNet/resolve/main/background_removal/birefnet.safetensors",
        "licenca": "MIT (BiRefNet)",
    },
]


def status(listar) -> list[dict]:
    """`listar(pasta)` = folder_paths.get_filename_list. Devolve cada modelo com `instalado`."""
    out = []
    for m in MODELOS:
        try:
            tem = m["arquivo"] in listar(m["pasta"])
        except Exception:  # pasta desconhecida nesta versão do ComfyUI
            tem = False
        out.append({**m, "instalado": tem})
    return out


def aviso_faltando(m: dict) -> str:
    return (f"CharLab: missing {m['papel']} '{m['arquivo']}'.\n"
            f"Download it from {m.get('url', m['link'])} and put it in ComfyUI/models/{m['pasta']}/ (license: {m['licenca']}).\n"
            f"Then restart ComfyUI, or pick another installed model in the node. 'Install CharLab.bat' can download it for you.")
