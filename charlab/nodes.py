"""Nós do CharLab para o ComfyUI. A lógica de pixel art está em core.py; aqui só a ponte com o ComfyUI."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

import numpy as np
import torch
from PIL import Image

import comfy.model_management
import folder_paths
import nodes as comfy_nodes

from . import biblioteca as bib
from . import core, frase, seguranca
from .models import MODELOS, aviso_faltando

RAIZ = Path(__file__).resolve().parent.parent
PRESETS = json.loads((RAIZ / "presets.json").read_text(encoding="utf-8"))
_PRESETS_MTIME = (RAIZ / "presets.json").stat().st_mtime


def recarregar_presets() -> None:
    """Relê o presets.json se ele mudou (ajustes valem na próxima geração, sem reiniciar o ComfyUI)."""
    global _PRESETS_MTIME
    arq = RAIZ / "presets.json"
    m = arq.stat().st_mtime
    if m != _PRESETS_MTIME:
        PRESETS.clear()
        PRESETS.update(json.loads(arq.read_text(encoding="utf-8")))
        _PRESETS_MTIME = m
PASTA_PALETAS = RAIZ / "palettes"
SEM_PALETA = "livre (sem paleta)"
NENHUMA = "nenhuma"
AUTOMATICA = "automática"
SO_COR = "nenhum (só recorte por cor)"
FUNDO_MARCADO = (255, 0, 255)  # RGB dos pixels transparentes salvos pelo CharLab (o editor de máscara perde o alfa)
CATEGORIA = "CharLab"


# ---------------------------------------------------------------- conversões


def tensor_para_pil(t: torch.Tensor) -> list[Image.Image]:
    arr = (t.detach().cpu().clamp(0, 1).numpy() * 255).round().astype(np.uint8)
    return [Image.fromarray(a[..., :3]) for a in arr]


def pil_para_tensor(ims: list[Image.Image]) -> torch.Tensor:
    return torch.from_numpy(np.stack([np.asarray(i.convert("RGB"), dtype=np.float32) / 255 for i in ims]))


def mascara_para_pil(m: torch.Tensor, i: int, tamanho: tuple[int, int]) -> Image.Image:
    if m.dim() == 4:  # [B, 1, H, W]
        m = m[:, 0]
    a = m[min(i, m.shape[0] - 1)] if m.dim() == 3 else m
    im = Image.fromarray((a.detach().cpu().clamp(0, 1).numpy() * 255).round().astype(np.uint8), "L")
    return im.resize(tamanho, Image.NEAREST) if im.size != tamanho else im


def pil_para_mascara(ims: list[Image.Image]) -> torch.Tensor:
    return torch.from_numpy(np.stack([np.asarray(i.convert("L"), dtype=np.float32) / 255 for i in ims]))


def empilhar_rgba(sprites: list[Image.Image]) -> tuple[torch.Tensor, torch.Tensor]:
    """Sprites de tamanhos diferentes → lote do mesmo tamanho (transparente em volta)."""
    w = max(s.width for s in sprites)
    h = max(s.height for s in sprites)
    telas = []
    for s in sprites:
        t = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        t.alpha_composite(s, ((w - s.width) // 2, h - s.height))
        telas.append(t)
    return pil_para_tensor(telas), pil_para_mascara([t.getchannel("A") for t in telas])


def juntar_rgba(sprite: torch.Tensor, alfa: torch.Tensor, i: int) -> Image.Image:
    rgb = tensor_para_pil(sprite[i:i + 1])[0].convert("RGBA")
    rgb.putalpha(mascara_para_pil(alfa, i, rgb.size).point(lambda v: 255 if v >= 128 else 0))
    return rgb


def sistemas() -> dict:
    arq = PASTA_PALETAS / "sistemas.json"
    return json.loads(arq.read_text(encoding="utf-8")).get("sistemas", {}) if arq.exists() else {}


def paletas() -> list[str]:
    """Menu de paletas: livre, sistemas (Game Boy, SNES...) e os .hex da pasta (os anexados também)."""
    PASTA_PALETAS.mkdir(exist_ok=True)
    sis = sistemas()
    usados = {v.get("arquivo") for v in sis.values()}
    return [SEM_PALETA] + list(sis) + sorted(p.name for p in PASTA_PALETAS.glob("*.hex") if p.name not in usados)


def ler_paleta(nome: str) -> tuple[list[tuple[int, int, int]], int, int]:
    """(cores fixas, bits por canal, limite típico de cores). Paleta livre/arquivo: sem bits nem limite."""
    if nome == SEM_PALETA:
        return [], 0, 0
    sis = sistemas()
    if nome in sis:
        v = sis[nome]
        cores = core.load_palette(PASTA_PALETAS / v["arquivo"]) if v.get("arquivo") else []
        return cores, int(v.get("bits", 0)), int(v.get("cores", 0))
    return core.load_palette(PASTA_PALETAS / nome), 0, 0


def lista(pasta: str) -> list[str]:
    try:
        return folder_paths.get_filename_list(pasta)
    except Exception:
        return []


def com_padrao(opcoes: list[str], padrao: str) -> tuple[list[str], dict]:
    return opcoes, ({"default": padrao} if padrao in opcoes else {})


def exigir(arquivo: str, pasta: str) -> None:
    if arquivo not in lista(pasta):
        m = next((m for m in MODELOS if m["arquivo"] == arquivo), None)
        raise RuntimeError(aviso_faltando(m) if m else f"CharLab: model '{arquivo}' not found in models/{pasta}.")


# ---------------------------------------------------------------- modelos (cache simples)

_CACHE: dict[str, tuple] = {}


def lora_extra_de(char: dict) -> tuple[str, float]:
    """Qual LoRA extra usar: a escolhida (automática = nenhuma)."""
    escolha = char.get("lora_extra", AUTOMATICA)
    if escolha == AUTOMATICA:
        return NENHUMA, 0.0
    return escolha, char.get("forca_lora_extra", 0.6)


_FAMILIAS: dict[str, str] = {}


def familia_lora(arquivo: str) -> str:
    """Família da LoRA pelo cabeçalho safetensors (sdxl, krea2, qwen); '' se não der para saber."""
    if arquivo in _FAMILIAS:
        return _FAMILIAS[arquivo]
    fam = ""
    try:
        import struct
        with open(folder_paths.get_full_path_or_raise("loras", arquivo), "rb") as f:
            cab = json.loads(f.read(struct.unpack("<Q", f.read(8))[0]))
        meta = cab.get("__metadata__") or {}
        base = (meta.get("ss_base_model_version") or meta.get("modelspec.architecture") or "").lower()
        chaves = " ".join(list(cab)[:200])
        if base.startswith("sdxl") or "lora_unet_" in chaves:
            fam = "sdxl"
        elif "krea2" in base or "txtfusion" in chaves or "text_fusion" in chaves:
            fam = "krea2"
        elif "qwen" in base or "img_mlp" in chaves:
            fam = "qwen"
    except Exception as e:  # noqa: BLE001
        print(f"[CharLab] could not read the header of {arquivo}: {e}")
    _FAMILIAS[arquivo] = fam
    return fam


def loras_auto(char: dict) -> list[tuple[str, float]]:
    """LoRAs dos controles de corpo para a família do modelo (força proporcional ao controle)."""
    cfg = PRESETS.get("loras_auto", {}).get(tipo_de(char).get("familia", "sdxl"), {})
    if not char.get("corpo") or not cfg:
        return []
    out = []
    for campo, c in cfg.items():
        if campo.startswith("_"):
            continue
        v = float(char.get(campo, 0) or 0)
        if abs(v) < 0.15 or c["arquivo"] not in lista("loras"):
            continue
        out.append((c["arquivo"], round(v * (c["max"] if v > 0 else -c["min"]), 2)))
    return out


def carregar_krea2(char: dict) -> tuple:
    t = tipo_de(char)
    u = unet_de(t)
    chave = ("krea2", u["arquivo"])
    if chave not in _CACHE:
        for arq, pasta in ((t["clip"], "text_encoders"), (t["vae"], "vae")):
            if arq not in lista(pasta):
                raise RuntimeError(f"CharLab: missing '{arq}' in models/{pasta} (Comfy-Org/Krea-2 on HuggingFace).")
        _CACHE.clear()
        model = comfy_nodes.UNETLoader().load_unet(u["arquivo"], "default")[0]
        clip = comfy_nodes.CLIPLoader().load_clip(t["clip"], t.get("clip_tipo", "krea2"))[0]
        vae = comfy_nodes.VAELoader().load_vae(t["vae"])[0]
        _CACHE[chave] = (model, clip, vae)
    model, clip, vae = _CACHE[chave]
    for arq, forca in loras_auto(char):
        if familia_lora(arq) not in ("", "krea2"):
            print(f"[CharLab] LoRA {arq} is not a krea2-family LoRA; skipped.")
            continue
        model = comfy_nodes.LoraLoaderModelOnly().load_lora_model_only(model, arq, forca)[0]
    return model, clip, vae


def carregar(ckpt: str, lora: str, forca: float, extra: str = NENHUMA, forca_extra: float = 0.0,
             pessoal: str | None = None, forca_pessoal: float = 0.8) -> tuple:
    if not lista("checkpoints"):
        raise RuntimeError(aviso_faltando(MODELOS[0]))
    exigir(ckpt, "checkpoints")
    if ckpt not in _CACHE:
        _CACHE.clear()
        _CACHE[ckpt] = comfy_nodes.CheckpointLoaderSimple().load_checkpoint(ckpt)
    model, clip, vae = _CACHE[ckpt]
    if lora != NENHUMA and forca:
        exigir(lora, "loras")
        model, clip = comfy_nodes.LoraLoader().load_lora(model, clip, lora, forca, forca)
    if extra != NENHUMA and forca_extra:
        exigir(extra, "loras")
        model, clip = comfy_nodes.LoraLoader().load_lora(model, clip, extra, forca_extra, forca_extra)
    if pessoal and forca_pessoal:
        import comfy.sd
        import comfy.utils
        dados = comfy.utils.load_torch_file(pessoal, safe_load=True)
        model, clip = comfy.sd.load_lora_for_models(model, clip, dados, forca_pessoal, forca_pessoal)
    return model, clip, vae


def chamar_no(classe: str, **valores):
    """Chama um nó de outro pacote (ex.: IP-Adapter) completando os campos com os padrões dele."""
    if classe not in comfy_nodes.NODE_CLASS_MAPPINGS:
        raise RuntimeError(AVISO_IPADAPTER)
    c = comfy_nodes.NODE_CLASS_MAPPINGS[classe]
    tipos = c.INPUT_TYPES()
    args = {}
    for grupo in ("required", "optional"):
        for nome, spec in tipos.get(grupo, {}).items():
            if nome in valores:
                args[nome] = valores[nome]
            elif grupo == "required":
                tipo, cfg = spec[0], (spec[1] if len(spec) > 1 else {})
                if isinstance(tipo, list):
                    args[nome] = cfg.get("default", tipo[0])
                elif "default" in cfg:
                    args[nome] = cfg["default"]
    return getattr(c(), c.FUNCTION)(**args)


AVISO_IPADAPTER = ("CharLab: 'ip-adapter' reference mode needs the ComfyUI_IPAdapter_plus pack "
                   "(github.com/cubiq/ComfyUI_IPAdapter_plus) and its models (CLIP Vision ViT-H in models/clip_vision, "
                   "ip-adapter-plus_sdxl_vit-h in models/ipadapter). Install and restart, or use 'img2img'.")


def aplicar_ipadapter(model, ref: dict):
    model, ipadapter = chamar_no("IPAdapterUnifiedLoader", model=model, preset=ref.get("preset", "PLUS (high strength)"))
    return chamar_no("IPAdapter", model=model, ipadapter=ipadapter, image=ref["imagem"], weight=ref["forca"],
                     start_at=0.0, end_at=1.0)[0]


def amostrar(char: dict, positivo: str, negativo: str, latente: dict, seed: int, denoise: float,
             ref: dict | None = None, regioes: list[str] | None = None,
             segundo: tuple[int, int, float] | None = None) -> tuple:
    """Amostra e decodifica. `segundo` = (largura, altura, denoise): amplia o latente e refina num segundo passe
    (o SDXL desenha a composição no tamanho nativo; gerar direto maior que ~1 MP duplica membros e torsos)."""
    krea2 = tipo_de(char).get("familia") == "krea2"
    if krea2:
        model, clip, vae = carregar_krea2(char)
        regioes = None  # prompt por região é do SDXL; no Krea2 a frase já separa cada pessoa
    else:
        model, clip, vae = carregar(char["modelo"], char["lora"], char["forca_lora"], *lora_extra_de(char),
                                    char.get("lora_personagem"), char.get("forca_lora_personagem", 0.8))
    amostra, agenda = char.get("sampler", "euler_ancestral"), char.get("scheduler", "normal")
    if ref and ref["modo"] == "ip-adapter":
        if krea2:
            raise RuntimeError("CharLab: ip-adapter mode works with sprite and anime only; for realistic use img2img.")
        model = aplicar_ipadapter(model, ref)
    base = comfy_nodes.CLIPTextEncode().encode(clip, positivo)[0]
    _, _, h8, w8 = latente["samples"].shape
    casal = casal_ppm() if regioes and len(regioes) > 1 else None
    if casal:
        model = acoplar(casal, model, clip, base, regioes, h8, w8)

    def condicionar(w: int, h: int):
        pos = base
        if regioes and len(regioes) > 1 and not casal:
            # vários personagens: cada um descrito na sua faixa da imagem (prompt por região, nós nativos), para as
            # descrições não se misturarem (o SDXL sozinho junta roupa e cabelo de um no outro)
            faixa = w // len(regioes)
            sobra = faixa // 6
            for i, texto in enumerate(regioes):
                x0 = max(i * faixa - sobra, 0)
                x1 = min((i + 1) * faixa + sobra, w)
                c = comfy_nodes.CLIPTextEncode().encode(clip, texto)[0]
                c = comfy_nodes.ConditioningSetArea().append(c, (x1 - x0) // 8 * 8, h, x0 // 8 * 8, 0, 1.0)[0]
                pos = comfy_nodes.ConditioningCombine().combine(pos, c)[0]
        return pos

    neg = comfy_nodes.CLIPTextEncode().encode(clip, negativo)[0]
    lat = comfy_nodes.common_ksampler(model, seed, char["passos"], char["cfg"], amostra, agenda,
                                      condicionar(w8 * 8, h8 * 8), neg, latente, denoise=denoise)[0]
    if segundo:
        w2, h2, d2 = segundo
        lat = comfy_nodes.LatentUpscale().upscale(lat, "bislerp", w2, h2, "disabled")[0]
        # o ksampler roda TODOS os passos mesmo com denoise baixo: 12 em vez de 28 dá a mesma imagem (teste 10/12/2026)
        lat = comfy_nodes.common_ksampler(model, seed + 1, max(8, round(char["passos"] * d2) + 1), char["cfg"], amostra, agenda,
                                          condicionar(w2, h2), neg, lat, denoise=d2)[0]
    return comfy_nodes.VAEDecode().decode(vae, lat)[0], vae


def tipo_de(char: dict) -> dict:
    """Preset do tipo (sprite, anime, realista); fichas antigas sem tipo = sprite."""
    tipos = PRESETS.get("tipos", {})
    return tipos.get(char.get("tipo") or "") or next(iter(tipos.values()), {"familia": "sdxl", "pixelar": True})


def estilo_de(char: dict) -> tuple[str, str]:
    """(positivo, negativo) do estilo: o do tipo (anime, realista) ou, no sprite, o do menu estilo."""
    t = tipo_de(char)
    if "positivo" in t:
        return t["positivo"], t.get("negativo", "")
    est = PRESETS["estilos"][char["estilo"]]
    return est["positivo"], est["negativo"]


def unet_de(t: dict) -> dict:
    """O primeiro modelo do tipo que está instalado (cada um com passos e cfg do autor)."""
    instalados = set(lista("unet")) | set(lista("diffusion_models"))
    for u in t.get("unets", []):
        if u["arquivo"] in instalados:
            return u
    nomes = ", ".join(u["arquivo"] for u in t.get("unets", []))
    raise RuntimeError(f"CharLab: no realistic model installed in models/unet ({nomes}).")


def masculino(aparencia: str) -> bool:
    homem = re.search(r"(?<![a-z])(1boy|\d?boys?|male|man|men)(?![a-z])", aparencia, re.IGNORECASE)
    mulher = re.search(r"(?<![a-z])(1girl|\d?girls?|female|woman|women)(?![a-z])", aparencia, re.IGNORECASE)
    return bool(homem) and not mulher


def sem_peso(tag: str) -> str:
    return re.sub(r"[()]|:[\d.]+", "", tag).strip().lower()


def pose_corpo(char: dict) -> dict:
    """Preset da pose do corpo escolhida ({} = da ficha)."""
    poses = PRESETS.get("poses_corpo", {})
    p = poses.get(char.get("pose_corpo") or "", {})
    return p if p.get("tags") else {}


def corte_efetivo(char: dict, enq: dict) -> tuple[str, bool]:
    """(tags de corte, se veio do foco). Foco escolhido manda; 'outro' usa o texto do usuário; depois, o corte da pose
    do corpo (ex.: de costas para pegar algo no chão); senão, o enquadramento."""
    foco = char.get("foco") or next(iter(PRESETS["focos"]))
    corte = PRESETS["focos"].get(foco)
    if corte is None:
        corte = char.get("foco_outro", "")
    if corte:
        return corte, True
    if pose_corpo(char).get("corte") and "full body" in sem_peso(enq.get("corte", "")):
        return pose_corpo(char)["corte"], False
    return enq.get("corte", ""), False


CONTAGEM = re.compile(r"^(\d\+?(girls?|boys?|others?)|solo|solo focus|multiple (girls|boys|people)|group)$")


def sem_contagem(texto: str) -> str:
    """Tira 1girl, solo, 2boys... (a contagem do grupo é montada à parte)."""
    return ", ".join(t.strip() for t in texto.split(",") if t.strip() and not CONTAGEM.match(sem_peso(t)))


def desc_companheiros(char: dict) -> list[str]:
    """Personagens já criados escolhidos pelo nome: aparência + roupa (a roupa sai quando o nível de roupa a troca)."""
    nivel = PRESETS["niveis_roupa"][char.get("nivel_roupa", len(PRESETS["niveis_roupa"]) - 1)]
    out = []
    for c in char.get("companheiros") or []:
        roupa = "" if nivel["substitui_roupa"] else c.get("roupa", "")
        out.append(", ".join(x for x in (c["aparencia"], roupa) if x and x.strip()))
    return out


def grupo_de(char: dict) -> tuple[int, list[str]]:
    """(quantos personagens, descrições dos outros): companheiros escolhidos pelo nome primeiro, depois as linhas do
    campo 'outros'. Companheiro escolhido aumenta o grupo sozinho; linhas a mais que a quantidade são ignoradas."""
    comps = desc_companheiros(char)
    n = max(int(PRESETS.get("grupos", {}).get(char.get("grupo") or "", 1)), 1 + len(comps))
    outros = comps + [x.strip() for x in (char.get("outros") or "").splitlines() if x.strip()]
    return n, outros[:max(n - 1, 0)]


def tags_contagem(principal: str, outros: list[str], n: int) -> str:
    """Contagem Danbooru do grupo (ex.: 2girls / 1girl, 1boy) a partir de quem é cada um."""
    homens = int(masculino(principal)) + sum(masculino(o) for o in outros)
    homens = min(homens, n)
    mulheres = n - homens
    partes = []
    if mulheres:
        partes.append(f"{mulheres}girl" + ("s" if mulheres > 1 else ""))
    if homens:
        partes.append(f"{homens}boy" + ("s" if homens > 1 else ""))
    if mulheres > 1:
        partes.append("multiple girls")
    if homens > 1:
        partes.append("multiple boys")
    return ", ".join(partes)


def casal_ppm():
    """O nó Attention Couple do ComfyUI-ppm, se instalado: cada personagem com o seu prompt sem vazar no outro."""
    return getattr(comfy_nodes, "NODE_CLASS_MAPPINGS", {}).get("AttentionCouplePPM")


def acoplar(casal, model, clip, base, regioes: list[str], h: int, w: int):
    """Faixas verticais que se sobrepõem (o toque entre eles cai na sobreposição); o prompt geral pesa 0,6 em tudo."""
    faixa = w / len(regioes)
    kw = {"model": model, "base_cond": base, "base_mask": torch.full((1, h, w), 0.6)}  # MASK do ComfyUI: [lote, h, w]
    for i, texto in enumerate(regioes, 1):
        m = torch.zeros((1, h, w))
        m[:, :, max(int((i - 1.25) * faixa), 0):min(int((i + 0.25) * faixa), w)] = 0.4
        kw[f"cond_{i}"] = comfy_nodes.CLIPTextEncode().encode(clip, texto)[0]
        kw[f"mask_{i}"] = m
    return casal.execute(**kw).args[0]


def regioes_grupo(char: dict) -> list[str]:
    """Um prompt por personagem do grupo (da esquerda para a direita): quem é, aparência, roupa e o estilo."""
    n, outros = grupo_de(char)
    acao = PRESETS.get("acoes", {}).get(char.get("acao") or "", {})
    if acao.get("parceiro"):  # interação a dois: prompt por região só quando eles não se tocam (conversando, lado a lado)
        if not acao.get("regioes") and not casal_ppm():  # com o Attention Couple as faixas se sobrepõem e o toque sai
            return []
        n, outros = 2, [parceiro_de(char)]
    if n < 2 or not outros:
        return []
    est = estilo_de(char)[0]
    nivel = PRESETS["niveis_roupa"][char.get("nivel_roupa", len(PRESETS["niveis_roupa"]) - 1)]
    roupa = "" if nivel["substitui_roupa"] else char["roupa"]
    # a dois: cada metade olha para o lado (sem isso, posam de costas um para o outro); a interação fica no prompt
    # geral. 'facing another' numa metade desenhava um par inteiro nela (teste real 02/12: 3 pessoas)
    junto = "looking to the side, from side" if acao.get("parceiro") else ""
    textos = []
    for desc, extra in [(char["aparencia"], roupa)] + [(o, "") for o in outros]:
        quem = "1boy" if masculino(desc) else "1girl"
        partes = ("adult", quem, "solo", sem_contagem(desc), extra, junto, est)
        textos.append(seguranca.idades_por_extenso(", ".join(x for x in partes if x)))
    return textos


PARTES_CORPO = ("pernas", "coxas", "bunda", "seios", "gordura", "musculos")


def tag_com_peso(tag: str, v: float) -> str:
    """Peso cresce com o valor do controle (1 + 0,15 × |v|, máx. 1,15); tags que já têm peso ficam como estão."""
    if "(" in tag or abs(v) < 0.05:
        return tag
    partes = [t.strip() for t in tag.split(",")]
    return ", ".join([f"({partes[0]}:{1 + 0.15 * abs(v):.2f})"] + partes[1:])


def tags_corpo(char: dict) -> str:
    """Tags dos controles de corpo. Controles em 0 não mexem em nada."""
    if not char.get("corpo"):
        return ""
    cfg = PRESETS.get("corpo", {})
    out = []
    for parte in PARTES_CORPO:
        v = float(char.get(f"corpo_{parte}", 0) or 0)
        if abs(v) < 0.15 or parte not in cfg:
            continue
        faixas = cfg[parte]["mais" if v > 0 else "menos"]
        out.append(tag_com_peso(faixas[1 if abs(v) >= 0.6 else 0], v))
    return ", ".join(out)








def parceiro_de(char: dict, padrao: bool = True) -> str:
    """O outro personagem das ações a dois: o texto do campo parceiro, senão o 1º companheiro escolhido pelo nome,
    senão (com `padrao`) um adulto genérico do outro gênero."""
    p = tirar_rotulos((char.get("parceiro") or "").strip())
    if not p and char.get("companheiros"):
        p = desc_companheiros(char)[0]
    if not p and padrao:
        p = "1girl, adult woman" if masculino(char["aparencia"]) else "1boy, adult man"
    return p


def tirar_rotulos(texto: str) -> str:
    """Tira de um campo de texto livre os rótulos dos seletores (ex.: 'da ficha (sem mudar)'), que às vezes vão parar
    nele quando um workflow antigo é carregado."""
    rotulos = set()
    for k in ("poses_corpo", "expressoes", "gestos_maos", "acoes", "angulos", "focos", "cenarios"):
        rotulos |= {sem_peso(x) for x in PRESETS.get(k, {}) if not x.startswith("_")}
    return ", ".join(t.strip() for t in texto.split(",") if t.strip() and sem_peso(t) not in rotulos)






def opcoes(chave: str) -> list[str]:
    """Itens de um menu do presets.json (sem as chaves _sobre)."""
    return [k for k in PRESETS.get(chave, {}) if not k.startswith("_")] or [""]


def cenario_de(char: dict) -> dict:
    """Preset do cenário escolhido ({} = fundo liso, que o Tirar Fundo recorta)."""
    c = PRESETS.get("cenarios", {}).get(char.get("cenario") or "", {})
    return c if c.get("tags") else {}


def acao_de(char: dict) -> dict:
    """Preset da ação escolhida ({} = nenhuma)."""
    a = PRESETS.get("acoes", {}).get(char.get("acao") or "", {})
    if not (a.get("tags") or a.get("parceiro")):
        return {}
    return a






def sem_postura(texto: str) -> str:
    """Tira tags de postura (standing, contrapposto...) quando uma pose do corpo foi escolhida."""
    postura = set(PRESETS.get("tags_de_postura", []))
    return ", ".join(t.strip() for t in texto.split(",") if t.strip() and sem_peso(t) not in postura)


def limpar_corte(texto: str, corte: str) -> str:
    """Tira do texto do usuário as tags de corte que brigam com o corte escolhido (ex.: 'full body' num busto)."""
    corte = sem_peso(corte)
    proibidas = [t for t in PRESETS.get("tags_de_corte", []) if t not in corte]
    if "full body" in corte or "cowboy" in corte:  # corpo inteiro e cowboy shot: ficar em pé combina
        proibidas = [t for t in proibidas if not t.startswith("standing")]
    texto = re.sub(r"(?<![\w])(\d) ?(girl|boy)(s?)(?![\w])", r"\1\2\3", texto)  # "1 girl" → "1girl" (tag Danbooru)
    partes = [x.strip() for x in texto.split(",")]
    return ", ".join(x for x in partes if x and sem_peso(x) not in proibidas)


def negativo_enquadramento(enq: dict, do_foco: bool) -> str:
    """Com foco escolhido, o negativo de corte do enquadramento (ex.: 'full body' no busto) sai."""
    if not do_foco:
        return enq["negativo"]
    corte_tags = set(PRESETS.get("tags_de_corte", [])) | {"legs", "feet"}
    return ", ".join(t.strip() for t in enq["negativo"].split(",") if sem_peso(t) not in corte_tags)


def tags_cena(char: dict, corte: str) -> list[str]:
    """Corte, expressão e mãos."""
    expr = PRESETS["expressoes"].get(char.get("expressao") or "", "")
    maos = PRESETS["gestos_maos"].get(char.get("gesto_maos") or "", "") if char.get("maos") else ""
    return [corte, expr, maos]


EXEMPLO_APARENCIA = EXEMPLO_ROUPA = EXEMPLO_INTIMA = EXEMPLO_POSE = ""  # nó novo abre em branco
FUNDOS_ANTIGOS = {"branco (recomendado)": "branco", "verde chroma (roupa ou cabelo claros)": "verde chroma"}


def roupa_final_texto(char: dict) -> str:
    return " ".join([char.get("roupa", ""), char.get("roupa_intima", "")])


def escolher_fundo(nome: str | None, aparencia: str, roupa: str) -> str:
    """Nome do fundo a usar. Automático: as regras de `fundo_auto` olham a aparência e a roupa (branco no fundo branco
    seria comido pelo recorte)."""
    fundos = PRESETS["fundos"]
    nome = FUNDOS_ANTIGOS.get(nome or "", nome)
    if nome in fundos and not fundos[nome].get("auto"):
        return nome
    auto = PRESETS.get("fundo_auto", {})
    texto = f"{aparencia} {roupa}".lower()
    for regra in auto.get("regras", []):
        if any(re.search(rf"(?<![a-z]){re.escape(t)}", texto) for t in regra["termos"]) and regra["fundo"] in fundos:
            return regra["fundo"]
    padrao = auto.get("padrao", "branco")
    return padrao if padrao in fundos else next(k for k, v in fundos.items() if not v.get("auto"))


def tamanho_geracao(char: dict, enq: dict) -> tuple[int, int]:
    """Tamanho da geração: o do enquadramento (ou o do grupo, mais largo) × a escala da resolução (múltiplo de 64)."""
    e = char.get("escala", 1.0)
    n, _ = grupo_de(char)
    acao = PRESETS.get("acoes", {}).get(char.get("acao") or "", {})
    if acao.get("parceiro"):
        n = 2
    larg, alt = PRESETS.get("tamanho_grupo", {}).get(str(n), [enq["largura"], enq["altura"]])
    if acao.get("formato"):
        larg, alt = acao["formato"]
    pc = pose_corpo(char)
    if n == 1 and pc and not enq.get("busto"):  # pose baixa numa tela alta = espaço vazio = figura a mais
        tags = sem_peso(pc["tags"])
        for k, f in PRESETS.get("formato_pose", {}).items():
            if not k.startswith("_") and any(t in tags for t in f["termos"]):
                larg, alt = f["tamanho"]
                break
    return (max(round(larg * e / 64) * 64, 512), max(round(alt * e / 64) * 64, 512))


def sem_repetir(texto: str) -> str:
    """Cada tag uma vez (repetir soma peso: 'wide hips' 3× vira uma massa); fica a versão com peso, no 1º lugar."""
    vistas: dict[str, int] = {}
    out: list[str] = []
    for t in (x.strip() for x in texto.split(",")):
        if not t:
            continue
        k = sem_peso(t)
        if k not in vistas:
            vistas[k] = len(out)
            out.append(t)
        elif "(" in t and "(" not in out[vistas[k]]:
            out[vistas[k]] = t
    return ", ".join(out)


def avisar_negativo_no_positivo(extra_pos: str) -> None:
    """Auditoria: tag de negativo escrita no extra_positivo pede o contrário do que se quer. Avisa no console."""
    suspeitas = [t.strip() for t in extra_pos.split(",")
                 if any(n in sem_peso(t) for n in PRESETS.get("tags_de_negativo", []))]
    if suspeitas:
        print(f"[CharLab] warning: {', '.join(suspeitas)} is in extra_positive (that asks for it in the image). "
              f"Did you mean extra_negative?")


def prompts(char: dict, extra_pos: str = "", extra_neg: str = "", roupa: str | None = None) -> tuple[str, str]:
    """Monta os prompts. Sempre passa pela trava de segurança (só adultos)."""
    recarregar_presets()
    est_pos, est_neg = estilo_de(char)
    tipo = tipo_de(char)
    avisar_negativo_no_positivo(extra_pos)
    enq = PRESETS["enquadramentos"][char["enquadramento"]]
    nivel = PRESETS["niveis_roupa"][char.get("nivel_roupa", len(PRESETS["niveis_roupa"]) - 1)]
    texto_roupa = char["roupa"] if roupa is None else roupa
    seguranca.conferir({"aparencia": char["aparencia"], "roupa": texto_roupa, "pose": char["pose"],
                        "extra_positivo": extra_pos, "foco_outro": char.get("foco_outro", ""),
                        "objeto": char.get("objeto", ""), "outros": char.get("outros", ""),
                        "parceiro": char.get("parceiro", ""), "cenario": cenario_de(char).get("tags", ""),
                        "companheiros": " ".join(c.get("aparencia", "") + " " + c.get("roupa", "")
                                                 for c in char.get("companheiros") or []),
                        "roupa_intima": char.get("roupa_intima", "") if nivel.get("intima") else ""},
                       char.get("nivel_roupa", 4))
    homem = masculino(char["aparencia"])
    tags_nivel = nivel["positivo_m"] if homem else nivel["positivo"]
    acao = acao_de(char)
    corpo = tags_corpo(char)
    intima = (char.get("roupa_intima") or "").strip()
    if intima and nivel.get("intima"):  # níveis 1 e 2: as peças descritas no lugar do genérico
        tags_nivel = f'{nivel["intima"]["base_m" if homem else "base"]}, {intima}'
    roupa_final = tags_nivel if nivel["substitui_roupa"] else ", ".join(x for x in (texto_roupa, tags_nivel) if x)
    cobertura = ""
    corte, do_foco = corte_efetivo(char, enq)
    aparencia = limpar_corte(tirar_rotulos(char["aparencia"]), corte)
    pose = limpar_corte(tirar_rotulos(char["pose"]), corte)
    pc = pose_corpo(char)
    if acao.get("substitui_pose"):  # a ação é a pose: a pose do corpo brigaria com ela
        pc = {}
    enq_tags = enq["tags"]
    if acao.get("parceiro"):  # a dois com roupa: olham um para o outro, não para a câmera (teste real 02/12)
        enq_tags = ", ".join(t.strip() for t in enq_tags.split(",") if sem_peso(t) != "looking at viewer")
    if pc:  # pose do corpo escolhida: entra antes da pose livre, e a postura do enquadramento (em pé) sai
        objeto = (char.get("objeto") or "").strip() or "object"
        pose = ", ".join(x for x in (pc["tags"].replace("{objeto}", objeto), sem_postura(pose)) if x)
        pose = limpar_corte(pose, corte)  # 'full body' da pose sai no busto e na selfie
        enq_tags = sem_postura(enq_tags)
    if acao.get("usa_maos"):  # a ação ocupa as mãos: as mãos da pose saem
        maos_pose = set(PRESETS.get("tags_de_maos", []))
        pose = ", ".join(t.strip() for t in pose.split(",") if t.strip() and sem_peso(t) not in maos_pose)
    angulo = PRESETS.get("angulos", {}).get(char.get("angulo") or "", "")
    corte_ang = PRESETS.get("corte_angulo", {}).get(char.get("angulo") or "")
    if corte_ang and not do_foco:  # olho de peixe, vista aérea, rente ao chão: corte próprio, sem candid nem full body
        corte = corte_ang
        tira = set(PRESETS.get("tira_com_angulo", []))
        enq_tags = ", ".join(t.strip() for t in enq_tags.split(",") if t.strip() and sem_peso(t) not in tira)
        pose = ", ".join(t.strip() for t in pose.split(",") if t.strip() and sem_peso(t) not in tira)
    if angulo:  # ângulo escolhido: as direções do enquadramento (from side, straight-on...) saem
        tirar = set(PRESETS.get("tags_de_angulo", []))
        enq_tags = ", ".join(t.strip() for t in enq_tags.split(",") if t.strip() and sem_peso(t) not in tirar)
    cam = ", ".join(t for t in (PRESETS.get(m, {}).get(char.get(c) or "", "") for m, c in
                                (("lentes", "lente"), ("cameras", "camera"), ("filtros", "filtro"), ("tons", "tom"))) if t)
    angulo = ", ".join(x for x in (angulo, cam) if x)  # lente, câmera, filtro e tom andam junto com o ângulo
    n_grupo, outros = grupo_de(char)
    if acao:  # ação: entra depois da pose; com parceiro, vira uma cena de 2 (sem prompt por região: eles se tocam)
        tags_acao = acao.get("tags", "")
        if acao.get("parceiro"):  # interação a dois (conversa, abraço...)
            n_grupo, outros = 2, [parceiro_de(char)]
        pose = ", ".join(x for x in (pose, tags_acao) if x)
        if acao.get("corte") and not do_foco:
            corte = acao["corte"]
    if n_grupo == 1:  # solo: sem contagem e sem 'solo' o modelo desenha folhas de pose com várias figuras
        tem = {sem_peso(t) for t in aparencia.split(",")}
        quem = "" if tem & {"1girl", "1boy", "1other"} else ("1boy" if homem else "1girl")
        aparencia = ", ".join(x for x in (quem, "" if "solo" in tem else "solo", aparencia) if x)
    if n_grupo > 1:  # vários personagens: contagem montada aqui, cada um descrito em seguida
        aparencia = ", ".join(x for x in (tags_contagem(char["aparencia"], outros, n_grupo), sem_contagem(aparencia)) if x)
    if char.get("biblioteca"):
        aparencia = f"{bib.gatilho(char['biblioteca'])}, {aparencia}"
    cen = cenario_de(char)
    # cenário: a cena vira o fundo (sem recorte); senão, a cor lisa que o Tirar Fundo recorta
    fundo = cen or PRESETS["fundos"][escolher_fundo(char.get("fundo"), char["aparencia"], texto_roupa)]
    # torso menor, pernas naturais (o nível de roupa pode ter a própria proporção: o nu precisa de mais)
    prop = (nivel.get("proporcao") or PRESETS.get("proporcao", {})) if "full body" in sem_peso(corte) else {}
    if prop and char.get("corpo") and abs(float(char.get("corpo_pernas", 0) or 0)) >= 0.15:
        neg_prop = prop.get("negativo", "")
        if float(char.get("corpo_pernas", 0) or 0) < 0:  # pernas curtas pedidas: 'short legs' sai do negativo
            neg_prop = ", ".join(t.strip() for t in neg_prop.split(",") if sem_peso(t) != "short legs")
        prop = {"negativo": neg_prop}  # o controle de pernas manda
    if prop and pc and not pc["tags"].startswith("standing"):
        # agachada, sentada, deitada...: "long legs" estica as pernas dobradas (fica monstruoso); só o negativo
        prop = {"negativo": prop.get("negativo", "")}
    extras = [limpar_corte(sem_contagem(o), corte) for o in outros] if n_grupo > 1 else []
    cena_char = char
    corte_cena, expr, maos = tags_cena(cena_char, corte)
    # corte e ângulo logo depois de quem é: lá no fim (45ª tag) o modelo os ignorava (auditoria 02/12/2026)
    partes = [aparencia, angulo, corte_cena, pose, corpo, roupa_final, *extras, expr, maos, enq_tags,
              prop.get("positivo", ""), fundo["tags"], est_pos, extra_pos]
    pos = sem_repetir(", ".join(p.strip().strip(",") for p in partes if p and p.strip()))
    if tipo.get("prompt") == "frase":  # Krea2: frase em linguagem natural, montada por regra (sem LLM)
        pos = frase.montar(est_pos, aparencia, corpo, roupa_final, extras,
                           ", ".join(x for x in (pose, expr, maos) if x),
                           ", ".join(x for x in (corte_cena, angulo, enq_tags) if x),
                           ", ".join(x for x in (fundo["tags"], extra_pos) if x),
                           int(char.get("nivel_roupa", len(PRESETS["niveis_roupa"]) - 1)), cobertura)
    negs = [PRESETS["negativo_base"], est_neg, negativo_enquadramento(enq, do_foco), nivel["negativo"], fundo["negativo"],
            pc.get("negativo", ""), prop.get("negativo", ""), PRESETS.get("negativo_solo", "") if n_grupo == 1 else "",
            acao.get("negativo", ""), char["negativo"], extra_neg]
    neg = ", ".join(n.strip().strip(",") for n in negs if n and n.strip())
    if n_grupo > 1:  # o negativo contra figuras duplicadas sairia brigando com o grupo
        neg = ", ".join(t.strip() for t in neg.split(",") if t.strip() and not CONTAGEM.match(sem_peso(t))
                        and sem_peso(t) not in ("2girls", "2boys"))
    if tipo.get("tira_negativo"):  # ex.: '3d, realistic photo' no negativo base brigaria com a foto
        tira = set(tipo["tira_negativo"])
        neg = ", ".join(t.strip() for t in neg.split(",") if t.strip() and sem_peso(t) not in tira)
    if cen:  # o negativo base proíbe cenário e sombra (bom para o fundo liso, ruim para a cena)
        livres = set(PRESETS.get("cenario_libera", []))
        neg = ", ".join(t.strip() for t in neg.split(",") if t.strip() and sem_peso(t) not in livres)
    if acao.get("libera"):  # tags do negativo que a ação libera
        livres = set(acao.get("libera", []))
        neg = ", ".join(t.strip() for t in neg.split(",") if t.strip() and sem_peso(t) not in livres)
    return seguranca.blindar(pos, neg)


def spec_de(char: dict) -> core.PixelSpec:
    enq = PRESETS["enquadramentos"][char["enquadramento"]]
    busto = bool(enq.get("busto"))
    largura, altura = char["largura"], char["altura"]
    if busto and not altura:
        largura = altura = char.get("busto_lado", 96)
    cores_fixas, bits, limite = ler_paleta(char["paleta"])
    cores = char["cores_max"] or limite or 40  # 0 = automático: limite típico do sistema, senão 40
    return core.PixelSpec(grade=char["grade"], largura=largura, altura=altura, busto=busto, ocupar=char["ocupar"],
                          cores=cores, contorno=char["contorno"] and not cenario_de(char), paleta=cores_fixas, bits=bits,
                          detalhe=char.get("detalhes", 0.0) or (0.25 if char.get("nivel_roupa", 4) == 0 else 0.0))


def mascara_fundo(imagens: list[Image.Image], modelo: str, por_cor: bool) -> list[Image.Image]:
    """'L' por imagem (255 = personagem): BiRefNet (se houver) e/ou recorte por cor; o que um chama de fundo sai."""
    bi: list[Image.Image | None] = [None] * len(imagens)
    if modelo != SO_COR:
        exigir(modelo, "background_removal")
        from comfy.bg_removal_model import load
        bg = load(folder_paths.get_full_path_or_raise("background_removal", modelo))
        if bg is None:
            raise RuntimeError(f"CharLab: '{modelo}' is not a valid background removal model.")
        m = bg.encode_image(pil_para_tensor(imagens))
        bi = [mascara_para_pil(m, i, im.size) for i, im in enumerate(imagens)]
    out = []
    for im, b in zip(imagens, bi):
        m = core.chroma_mask(im, b) if por_cor else None  # fundo liso: recorte pela cor, o BiRefNet só reforça
        if m is None:
            if por_cor:
                print("[CharLab] fundo não é liso: recorte só pelo modelo de fundo.")
            m = b if b is not None else core.color_background_mask(im)
        out.append(m)
    return out


def ampliar_para_ver(sprites: list[Image.Image], fator: int) -> torch.Tensor:
    """Prévia: sprite ampliado sobre fundo escuro neutro (como na mesa do jogo)."""
    telas = []
    w = max(s.width for s in sprites) * fator
    h = max(s.height for s in sprites) * fator
    for s in sprites:
        t = Image.new("RGBA", (w, h), (36, 34, 44, 255))
        g = core.upscale(s, fator)
        t.alpha_composite(g, ((w - g.width) // 2, h - g.height))
        telas.append(t)
    return pil_para_tensor(telas)


# ---------------------------------------------------------------- nós


CONTROLES_CORPO = ["corpo_pernas", "corpo_coxas", "corpo_bunda", "corpo_seios", "corpo_gordura", "corpo_musculos"]
SECOES_PERSONAGEM = {  # caixa → (rótulo, aberta por padrão, campos)
    "ver_roupa": ("Roupa", True, ["roupa", "nivel_roupa", "intima_tipo", "roupa_intima"]),
    "ver_pose": ("Pose e expressão", True, ["pose_corpo", "objeto", "acao", "parceiro", "pose",
                                            "gesto_maos", "expressao"]),
    "ver_cena": ("Câmera, cenário e grupo", True, ["enquadramento", "angulo", "foco", "foco_outro", "cenario", "grupo",
                                                   "companheiro_1", "companheiro_2", "outros"]),
    "ver_estilo": ("Estilo e cores", True, ["estilo", "paleta", "resolucao", "fundo", "contorno", "detalhes", "negativo"]),
    "ver_modelos": ("Modelos", False, ["modelo", "lora", "forca_lora", "lora_extra", "forca_lora_extra"]),
}


def companheiros() -> dict[str, dict]:
    return bib.fichas_salvas(Path(folder_paths.get_output_directory()))


def escolher_companheiros(*nomes: str) -> list[dict]:
    """Fichas dos companheiros escolhidos pelo nome (o mesmo nome duas vezes conta uma)."""
    todos = companheiros()
    out = []
    for n in dict.fromkeys(nomes):
        if n and n != bib.NENHUM_COMP:
            if n not in todos:
                raise ValueError(f"CharLab: character '{n}' was not found in the library or the saved sheets.")
            out.append(todos[n])
    return out


class CharLabPersonagem:
    DESCRIPTION = ("Ficha do personagem: aparência, roupa, pose, expressão, enquadramento, foco, mãos, estilo, paleta e "
                   "modelos. 'biblioteca' puxa a identidade (e a LoRA treinada) de um personagem guardado. "
                   "Ligue a saída em CharLab Gerar, CharLab Pixelar e CharLab Inpaint.")

    @classmethod
    def INPUT_TYPES(cls):
        ckpts, ckpt_cfg = com_padrao(lista("checkpoints") or [MODELOS[0]["arquivo"]], PRESETS["modelo_padrao"])
        loras, lora_cfg = com_padrao([NENHUMA] + lista("loras"), PRESETS["lora_padrao"])
        campos = {
            "tipo": (list(PRESETS["tipos"]), {"tooltip": "O que gerar: sprite (pixel art de verdade, como sempre), anime "
                     "(ilustração do Animagine, sem pixelar) ou realista (foto, com o Krea2). O tipo escolhe o modelo, "
                     "as LoRAs, o jeito de escrever o prompt e se a imagem vira pixel art."}),
            "nome": ("STRING", {"default": "character", "tooltip": "Nome do personagem (vira a pasta em output/CharLab e o nome na biblioteca)."}),
            "biblioteca": ([bib.NENHUM] + bib.nomes(), {"tooltip":
                "Personagem guardado na biblioteca: a aparência, o negativo, o estilo, a paleta e os modelos vêm de lá "
                "(e a LoRA treinada dele, se houver). Roupa, pose, expressão e enquadramento continuam valendo daqui."}),
            "aparencia": ("STRING", {"multiline": True, "default": EXEMPLO_APARENCIA, "tooltip":
                "Quem é, corpo, rosto, cabelo e olhos, em tags inglesas separadas por vírgula (estilo Danbooru), nesta ordem: "
                "1girl/1boy, solo → idade adulta e corpo → pele → cabelo (cor, comprimento, corte, franja) → olhos → rosto "
                "(maquiagem, sardas, piercings). Uma ideia por tag, sem frases. Peso: (red eyes:1.2) reforça, 1.4 no máximo. "
                "Não diga o corte (full body, upper body) nem a expressão: o enquadramento e a expressão cuidam disso."}),
            "corpo": ("BOOLEAN", {"default": False, "label_on": "ajustar corpo", "label_off": "corpo da ficha",
                                  "tooltip": "Liga os controles de corpo (pernas, coxas, bunda, seios, gordura, músculos)."}),
            "corpo_pernas": ("FLOAT", {"default": 0.0, "min": -1.0, "max": 1.0, "step": 0.1, "display": "slider",
                                     "tooltip": "-1 = pernas curtas · 0 = como a ficha · 1 = pernas longas"}),
            "corpo_coxas": ("FLOAT", {"default": 0.0, "min": -1.0, "max": 1.0, "step": 0.1, "display": "slider",
                                     "tooltip": "-1 = coxas finas · 0 = como a ficha · 1 = coxas grossas"}),
            "corpo_bunda": ("FLOAT", {"default": 0.0, "min": -1.0, "max": 1.0, "step": 0.1, "display": "slider",
                                     "tooltip": "-1 = bunda pequena · 0 = como a ficha · 1 = bunda grande"}),
            "corpo_seios": ("FLOAT", {"default": 0.0, "min": -1.0, "max": 1.0, "step": 0.1, "display": "slider",
                                     "tooltip": "-1 = peito reto · 0 = como a ficha · 1 = seios enormes"}),
            "corpo_gordura": ("FLOAT", {"default": 0.0, "min": -1.0, "max": 1.0, "step": 0.1, "display": "slider",
                                     "tooltip": "-1 = magra · 0 = como a ficha · 1 = gorda"}),
            "corpo_musculos": ("FLOAT", {"default": 0.0, "min": -1.0, "max": 1.0, "step": 0.1, "display": "slider",
                                     "tooltip": "-1 = sem músculos · 0 = como a ficha · 1 = musculosa"}),
            "roupa": ("STRING", {"multiline": True, "default": EXEMPLO_ROUPA, "tooltip":
                "De cima para baixo, cada peça com a cor: parte de cima → parte de baixo → meias → sapatos → acessórios. "
                "Cor na frente da peça (black vest, não vest black). Peças da cor do fundo (branco no fundo branco) pedem "
                "outro fundo; o automático já troca. No inpaint, é trocada pelo texto do nó CharLab Inpaint."}),
            "nivel_roupa": ("INT", {"default": len(PRESETS["niveis_roupa"]) - 1, "min": 0,
                                    "max": len(PRESETS["niveis_roupa"]) - 1, "step": 1, "display": "slider",
                                    "tooltip": "Quantidade de roupa: " + ", ".join(f"{i} = {n['nome']}" for i, n in
                                                                                 enumerate(PRESETS["niveis_roupa"]))
                                               + ". Do nível de roupa de banho para baixo, a roupa da ficha é trocada pelo "
                                                 "nível. Só personagens adultos (trava de segurança sempre ligada)."}),
            "intima_tipo": (opcoes("roupas_intimas"), {"tooltip": "Níveis 1 e 2: a roupa de baixo (calcinha e sutiã, "
                            "fio dental, biquínis, maiô, cinta-liga...). 'custom' abre o campo para escrever."}),
            "roupa_intima": ("STRING", {"default": EXEMPLO_INTIMA, "tooltip":
                "Com 'custom (escrever)': as peças com cor e material, em inglês (ex.: black lace bra, black lace "
                "panties, garter belt; ou red string bikini)."}),
            "pose": ("STRING", {"default": EXEMPLO_POSE, "tooltip": "Pose e ação em tags (ex.: standing, hand on hip, "
                                "arms behind back, leaning forward). Opcional: o enquadramento já posiciona."}),
            "pose_corpo": (list(PRESETS["poses_corpo"]), {"tooltip": "Pose do corpo inteiro (agachada, de cócoras, "
                "ajoelhada, deitada, pegando algo no chão, tomando banho, manipulando um objeto...). Entra antes da pose "
                "livre e tira o 'em pé' do enquadramento. Poses com 'objeto' abrem o campo objeto. Chuveiro e banheira "
                "trazem cenário: o recorte cai no BiRefNet."}),
            "objeto": ("STRING", {"default": "", "tooltip": "Só nas poses com objeto: o que ela segura ou usa, em inglês "
                                  "(ex.: smartphone, coffee cup, katana, book, game controller). Vazio = object."}),
            "acao": ([k for k in PRESETS["acoes"] if not k.startswith("_")], {"tooltip":
                "Ação, separada da pose. Só adultos."}),
            "parceiro": ("STRING", {"default": "", "tooltip": "Só na ação a dois: o outro personagem, em tags (ex.: 1boy, "
                         "adult man, short black hair, muscular). Adulto, sempre."}),
            "cenario": (list(PRESETS["cenarios"]), {"tooltip": "Onde a cena acontece (quarto, banheiro, metrô, sala de "
                        "aula, escritório, parque, rua, balada...). 'nenhum' = fundo liso, que o Tirar Fundo recorta. Com um "
                        "cenário, a imagem sai inteira, com o cenário, sem fundo transparente e sem contorno. Cenários de "
                        "escola não valem com pouca roupa (trava de segurança)."}),
            "companheiro_1": ([bib.NENHUM_COMP] + list(companheiros()), {"tooltip": "Personagem já criado, pelo nome "
                              "(da biblioteca ou de uma ficha salva): entra na imagem com a aparência e a roupa dele. "
                              "Também é o parceiro nas ações a dois. Escolher aqui já aumenta o grupo."}),
            "companheiro_2": ([bib.NENHUM_COMP] + list(companheiros()), {"tooltip": "Mais um personagem já criado, pelo nome."}),
            "grupo": (list(PRESETS["grupos"]), {"tooltip": "Quantos personagens na imagem. O principal é o da aparência e da "
                      "roupa; com 2 ou 3, descreva os outros no campo 'outros' (uma linha por personagem). Todos adultos."}),
            "outros": ("STRING", {"multiline": True, "default": "", "tooltip": "Só com 2 ou 3 personagens: uma linha por "
                       "personagem, com aparência e roupa (ex.: 1boy, adult man, short black hair, black suit). A pose e o "
                       "enquadramento valem para o grupo. Mais personagens = cada um menor e com menos detalhe."}),
            "expressao": (list(PRESETS["expressoes"]), {"tooltip": "Expressão do rosto (tags Danbooru no prompt)."}),
            "enquadramento": (list(PRESETS["enquadramentos"]), {"tooltip": "Corpo inteiro, busto (retrato quadrado), selfies (de frente, de cima, de baixo, de lado, no espelho), foto posada, foto de tripé ou foto candid. O corte e a posição da câmera são automáticos."}),
            "angulo": (list(PRESETS["angulos"]), {"tooltip": "Ângulo da câmera, somado ao enquadramento: de frente, três "
                       "quartos, perfil, de costas, por cima do ombro, de cima, de baixo, vista aérea, rente ao chão, "
                       "inclinado, olho de peixe, pov."}),
            "foco": (list(PRESETS["focos"]), {"tooltip": "O que aparece em destaque na foto. 'automático' = o corte do enquadramento; 'outro' abre um campo de texto."}),
            "foco_outro": ("STRING", {"default": "", "tooltip": "Só com foco = outro: descreva o enquadramento (tags)."}),
            "gesto_maos": (list(PRESETS["gestos_maos"]), {"tooltip": "O que as mãos fazem (sinal de paz, tchauzinho, "
                           "joinha...). 'nenhum' = mãos livres."}),
            "negativo": ("STRING", {"default": "", "tooltip": "O que evitar só neste personagem (ex.: green hair)."}),
            "estilo": (list(PRESETS["estilos"]), {"tooltip": "Conjunto de tags de estilo (presets.json)."}),
            "paleta": (paletas(), {"tooltip": "Cores livres, um sistema (Game Boy, NES, SNES, Mega Drive, PC-98, PS1, N64...) ou uma paleta .hex (anexe novas pela aba CharLab (i) → Paletas)."}),
            "resolucao": (list(PRESETS["resolucoes"]), {"tooltip": "Quantos pixels o sprite tem. " + "; ".join(
                f"{k}: {v['_sobre']}" for k, v in PRESETS["resolucoes"].items()) + ". Detalhes finos (arrastão, renda, "
                "piercing) só cabem em alta ou fina."}),
            "fundo": (list(PRESETS["fundos"]), {"tooltip": "Cor lisa em que o modelo desenha; o CharLab Tirar Fundo recorta "
                      "por essa cor, pixel a pixel. Automático: cinza quando a aparência ou a roupa têm branco, prata, loiro, "
                      "pele clara ou tons pastel; senão, branco. Verde, azul e magenta tingem um pouco a roupa."}),
            "contorno": ("BOOLEAN", {"default": True, "tooltip": "Contorno escuro colorido na silhueta (só a borda externa)."}),
            "detalhes": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 0.5, "step": 0.05, "display": "slider", "tooltip":
                "Preservar detalhes na redução: 0 = cor mediana de cada bloco (no nível de roupa 0, vira 0,25 sozinho); 0,2 a 0,35 = "
                "detalhes pequenos que contrastam (olhos, boca, fivelas) não somem. Valores altos sujam."}),
            "modelo": (ckpts, ckpt_cfg),
            "lora": (loras, lora_cfg),
            "forca_lora": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 2.0, "step": 0.05}),
            "lora_extra": ([AUTOMATICA, NENHUMA] + lista("loras"), {"tooltip":
                "Segunda LoRA, somada à de pixel art."}),
            "forca_lora_extra": ("FLOAT", {"default": 0.6, "min": 0.0, "max": 2.0, "step": 0.05}),
            "avancado": ("BOOLEAN", {"default": False, "label_on": "avançado (manual)", "label_off": "automático",
                                     "tooltip": "Desligado: tamanho, grade e cores são automáticos pelo enquadramento e "
                                                "pela paleta. Ligado: mostra os campos abaixo."}),
            "largura": ("INT", {"default": 0, "min": 0, "max": 512, "tooltip": "Tela final em px. 0 = automático (busto: 96×96; corpo: recorta no personagem)."}),
            "altura": ("INT", {"default": 0, "min": 0, "max": 512, "tooltip": "0 = automático. Menos de 24 é ignorado."}),
            "ocupar": ("FLOAT", {"default": 0.92, "min": 0.6, "max": 1.0, "step": 0.01, "tooltip": "Busto: quanto da altura da tela o quadro gerado ocupa (o resto vira margem acima da cabeça)."}),
            "grade": ("INT", {"default": 0, "min": 0, "max": 16, "tooltip": "Tamanho do pixel falso do modelo. 0 = detectar (a LoRA pixel-art-xl dá 8). Menos de 4 é ignorado."}),
            "cores_max": ("INT", {"default": 0, "min": 0, "max": 256, "tooltip": "Limite de cores do sprite. 0 = automático (o limite típico do sistema escolhido, ou 40)."}),
        }
        # seções com uma caixa de abrir/fechar (como o 'avançado'): só mostram/escondem os campos, não mudam a geração
        for chave, (rotulo, aberta, _) in SECOES_PERSONAGEM.items():
            campos[chave] = ("BOOLEAN", {"default": aberta, "label_on": f"▼ {rotulo}", "label_off": f"▶ {rotulo}",
                                         "tooltip": f"Mostra ou esconde os campos de {rotulo.lower()}. Não muda a geração."})
        ordem = ["tipo", "nome", "biblioteca", "aparencia", "corpo", *CONTROLES_CORPO]
        for chave, (_, _, nomes) in SECOES_PERSONAGEM.items():
            ordem += [chave, *nomes]
        ordem += ["avancado", "largura", "altura", "ocupar", "grade", "cores_max"]
        assert set(ordem) == set(campos), set(ordem) ^ set(campos)
        if seguranca.SFW:  # edição SFW: sem os níveis abaixo de roupa de banho
            campos["nivel_roupa"][1]["min"] = 2
        return {"required": {k: campos[k] for k in ordem}}

    RETURN_TYPES = ("CHARLAB_PERSONAGEM",)
    RETURN_NAMES = ("personagem",)
    FUNCTION = "criar"
    CATEGORY = CATEGORIA

    def criar(self, nome, biblioteca, aparencia, roupa, nivel_roupa, pose, expressao, enquadramento, foco, foco_outro,
              gesto_maos, negativo, estilo, paleta, contorno, detalhes, modelo, lora, forca_lora, lora_extra,
              forca_lora_extra, avancado, largura, altura, ocupar, grade, cores_max, fundo=None, roupa_intima="",
              resolucao="normal", pose_corpo="", objeto="", angulo="", grupo="", outros="", corpo=False,
              corpo_pernas=0.0, corpo_coxas=0.0, corpo_bunda=0.0, corpo_seios=0.0, corpo_gordura=0.0,
              corpo_musculos=0.0, 
              acao="nenhuma", parceiro="", cenario="", companheiro_1="", companheiro_2="", tipo="", maos=None,
              intima_tipo="", lente="", camera="", filtro="", tom="", **_secoes):
        # v11: a caixa 'maos' virou a opção 'nenhum' do gesto; fichas antigas com maos=False ficam sem gesto
        maos = maos is not False and bool(PRESETS["gestos_maos"].get(gesto_maos or ""))
        campos = {k: v for k, v in locals().items() if k not in ("self", "_secoes")}  # a ficha como foi preenchida (prompts salvos)
        # roupa de baixo: um item do menu, ou o texto livre ('custom'; fichas antigas sem o menu e com texto também)
        pecas = PRESETS.get("roupas_intimas", {}).get(intima_tipo or "", "")
        roupa_intima = pecas if pecas else (roupa_intima if not intima_tipo or intima_tipo.startswith(("custom", "auto"))
                                            else "")
        res = PRESETS["resolucoes"].get(resolucao) or next(iter(PRESETS["resolucoes"].values()))
        if not avancado:  # automático: nada de tamanho, grade ou cores escolhidos à mão
            largura = altura = cores_max = 0
            grade = res.get("grade", 0)
            ocupar = 0.92
        else:  # valores que quebram a geração viram automático
            grade = grade if grade >= 4 else 0
            altura = altura if altura >= 24 else 0
            largura = largura if largura >= 24 else 0
            ocupar = max(ocupar, 0.6)
        char = {"nome": nome.strip() or "character", "aparencia": aparencia, "roupa": roupa, "pose": pose,
                "nivel_roupa": nivel_roupa, "expressao": expressao, "foco": foco, "foco_outro": foco_outro,
                "maos": maos, "gesto_maos": gesto_maos, "negativo": negativo, "enquadramento": enquadramento,
                "estilo": estilo, "paleta": paleta, "largura": largura, "altura": altura, "ocupar": ocupar,
                "grade": grade, "cores_max": cores_max, "contorno": contorno, "modelo": modelo, "lora": lora,
                "forca_lora": forca_lora, "lora_extra": lora_extra or AUTOMATICA, "forca_lora_extra": forca_lora_extra,
                "detalhes": detalhes, "biblioteca": None, "roupa_intima": roupa_intima, "resolucao": resolucao,
                "pose_corpo": pose_corpo, "objeto": objeto, "angulo": angulo, "grupo": grupo, "outros": outros,
                "corpo": corpo, "corpo_pernas": corpo_pernas, "corpo_coxas": corpo_coxas, "corpo_bunda": corpo_bunda,
                "corpo_seios": corpo_seios, "corpo_gordura": corpo_gordura, "corpo_musculos": corpo_musculos,
                "acao": acao, "parceiro": parceiro,
                "tipo": tipo, "cenario": cenario, "companheiros": escolher_companheiros(companheiro_1, companheiro_2),
                "intima_tipo": intima_tipo,
                "lente": lente, "camera": camera, "filtro": filtro, "tom": tom,
                "campos": campos,
                "escala": res.get("escala", 1.0), "busto_lado": res.get("busto", 96),
                "segundo_passe": res.get("segundo_passe", 0)}
        if biblioteca and biblioteca != bib.NENHUM:
            f = bib.ficha(biblioteca)
            char.update({c: f[c] for c in bib.CAMPOS_IDENTIDADE if c in f})
            char["nome"], char["biblioteca"] = f["nome"], f["nome"]
            treinada = bib.lora_treinada(f["nome"], Path(folder_paths.get_output_directory()))
            char["lora_personagem"] = str(treinada) if treinada else None
        # resolução fina: a LoRA de pixel art mais fraca (a ficha guarda a força escolhida, sem esse ajuste)
        char["forca_lora_base"] = char["forca_lora"]
        char["forca_lora"] = char["forca_lora"] * res.get("forca_lora", 1.0)
        est = PRESETS["estilos"][char["estilo"]]
        char["passos"], char["cfg"] = est.get("passos", 28), est.get("cfg", 5.0)
        t = tipo_de(char)
        if t.get("familia") == "krea2":
            u = unet_de(t)
            char.update(passos=u["passos"], cfg=u["cfg"], sampler=t.get("sampler", "euler"),
                        scheduler=t.get("scheduler", "simple"), modelo=u["arquivo"], lora=NENHUMA,
                        lora_personagem=None, segundo_passe=0)  # Krea2 gera bem até 2 MP: sem segundo passe
        elif "lora" in t:  # anime: sem a LoRA de pixel art
            char["lora"] = t["lora"]
        # guardas (auditoria 02/12/2026: 78% das fichas de 30/11 saíram com os valores deslocados no workflow)
        if char["negativo"].strip().lower().endswith(".hex") or char["negativo"] in paletas():
            char["negativo"] = ""
        char["foco_outro"] = tirar_rotulos(char.get("foco_outro") or "")
        if t.get("pixelar") and char["lora"] != NENHUMA and not char["forca_lora"]:
            raise ValueError("CharLab: pixel-art LoRA strength is 0 (Models section), so the sprite would have "
                             "no pixel art. Set 1.0, or pick 'none' as the LoRA if that is on purpose.")
        char["fundo"] = escolher_fundo(fundo, char["aparencia"], roupa_final_texto(char))
        seguranca.conferir({"aparencia": char["aparencia"], "roupa": roupa, "pose": pose, "foco_outro": foco_outro,
                            "roupa_intima": roupa_intima, "objeto": objeto, "outros": outros, "parceiro": parceiro,
                            "cenario": cenario_de(char).get("tags", ""),
                            "companheiros": " ".join(f"{c['aparencia']} {c.get('roupa', '')}" for c in char["companheiros"])},
                           nivel_roupa)
        return (char,)


class CharLabGuardarBiblioteca:
    DESCRIPTION = ("Guarda o personagem na biblioteca (a identidade: aparência, negativo, estilo, paleta, modelos) e as "
                   "imagens que chegarem aqui como material de treino. Ligue a 'imagem' do CharLab Gerar e rode algumas "
                   "vezes com seeds diferentes; apague na aba CharLab (i) → Biblioteca as que não parecem o personagem. "
                   "Com 10 a 20 imagens boas, use o template CharLab 5 · Treinar personagem.")

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"personagem": ("CHARLAB_PERSONAGEM",)},
                "optional": {"imagens": ("IMAGE", {"tooltip": "Imagens brutas do CharLab Gerar (não as pixeladas)."}),
                             "atualizar_ficha": ("BOOLEAN", {"default": True, "tooltip": "Regrava a identidade com a ficha atual."})}}

    RETURN_TYPES = ()
    FUNCTION = "guardar"
    OUTPUT_NODE = True
    CATEGORY = CATEGORIA

    def guardar(self, personagem, imagens=None, atualizar_ficha=True):
        nome = personagem.get("biblioteca") or personagem["nome"]
        if atualizar_ficha or nome not in bib.nomes():
            bib.guardar_ficha({**personagem, "nome": nome})
        salvos = bib.guardar_imagens(nome, tensor_para_pil(imagens)) if imagens is not None else []
        total = len(bib.imagens(nome))
        print(f"[CharLab] library/{bib.slug(nome)}: +{len(salvos)} images ({total} total)")
        return {"ui": {"text": [f"{nome}: {total} images"]}}


class CharLabDadosTreino:
    DESCRIPTION = ("Material de treino de um personagem da biblioteca para os nós nativos de treino do ComfyUI "
                   "(MakeTrainingDataset → TrainLoraNode → SaveLoRA). Use o template CharLab 5 · Treinar personagem.")

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"personagem": (bib.nomes() or ["(biblioteca vazia)"],),
                             "lado": ("INT", {"default": 768, "min": 512, "max": 1536, "step": 64,
                                              "tooltip": "As imagens viram quadrados deste tamanho (fundo branco). Numa RTX 3060: 512 ≈ 4 s/passo, 768 ≈ 10 s, 1024 ≈ 16 s."})}}

    RETURN_TYPES = ("IMAGE", "STRING", "STRING")
    RETURN_NAMES = ("imagens", "legenda", "prefixo")
    OUTPUT_IS_LIST = (True, False, False)
    FUNCTION = "dados"
    CATEGORY = CATEGORIA

    def dados(self, personagem, lado):
        arquivos = bib.imagens(personagem)
        if len(arquivos) < 4:
            raise RuntimeError(f"CharLab: '{personagem}' has {len(arquivos)} library images; save at least 4 "
                               f"(10 to 20 is best) with CharLab Save to Library.")
        lista_ims = []
        for f in arquivos:
            im = Image.open(f).convert("RGB")
            im.thumbnail((lado, lado), Image.LANCZOS)
            tela = Image.new("RGB", (lado, lado), (255, 255, 255))
            tela.paste(im, ((lado - im.width) // 2, (lado - im.height) // 2))
            lista_ims.append(pil_para_tensor([tela]))
        return (lista_ims, bib.legenda(personagem), f"{bib.PREFIXO_LORA}/{bib.slug(personagem)}")


class CharLabReferencia:
    DESCRIPTION = ("Imagens de referência para o CharLab Gerar (carregue com Carregar Imagem; várias = Image Batch). "
                   "img2img: parte da referência e redesenha por cima (copia cores e composição, inclusive a pose). "
                   "ip-adapter: copia rosto, cabelo, roupa e cores sem copiar a pose (precisa do ComfyUI_IPAdapter_plus). "
                   "Use só imagens que você tem direito de usar.")

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "imagem": ("IMAGE",),
            "modo": (["img2img", "ip-adapter"],),
            "forca": ("FLOAT", {"default": 0.6, "min": 0.05, "max": 1.0, "step": 0.05, "display": "slider",
                                "tooltip": "Quanto a referência manda. img2img: 1 = quase igual à referência; "
                                           "ip-adapter: peso da referência (0,5 a 0,8 costuma ser bom)."}),
        }}

    RETURN_TYPES = ("CHARLAB_REFERENCIA",)
    RETURN_NAMES = ("referencia",)
    FUNCTION = "referenciar"
    CATEGORY = CATEGORIA

    def referenciar(self, imagem, modo, forca):
        if modo == "ip-adapter" and "IPAdapterUnifiedLoader" not in comfy_nodes.NODE_CLASS_MAPPINGS:
            raise RuntimeError(AVISO_IPADAPTER)
        return ({"imagem": imagem, "modo": modo, "forca": forca},)


def latente_referencia(ref: dict, vae, largura: int, altura: int, variacoes: int) -> dict:
    """img2img: a referência recortada (cobrindo) no tamanho da geração e codificada pelo VAE."""
    ims = tensor_para_pil(ref["imagem"])
    telas = []
    for k in range(variacoes):
        im = ims[k % len(ims)]
        escala = max(largura / im.width, altura / im.height)
        im = im.resize((round(im.width * escala), round(im.height * escala)), Image.LANCZOS)
        x, y = (im.width - largura) // 2, (im.height - altura) // 2
        telas.append(im.crop((x, y, x + largura, y + altura)))
    return comfy_nodes.VAEEncode().encode(vae, pil_para_tensor(telas))[0]


PASTA_PROMPTS = bib.PASTAS_PROMPTS[0]  # dentro de output/
PASTAS_PROMPTS_LIDAS = bib.PASTAS_PROMPTS


def salvar_prompt(char: dict, pos: str, neg: str, seed: int, variacoes: int, larg: int, alt: int, ref) -> Path | None:
    """Guarda a ficha preenchida + os prompts finais em output/CharLab/prompts/<nome>/ (JSON para reaproveitar na aba (i)
    ou com --ficha na CLI, e .txt para copiar)."""
    import datetime
    try:
        pasta = Path(folder_paths.get_output_directory()) / PASTA_PROMPTS / bib.slug(char["nome"])
        pasta.mkdir(parents=True, exist_ok=True)
        agora = datetime.datetime.now()
        base = pasta / f"{agora:%Y%m%d-%H%M%S}_seed{seed}"
        dados = {"nome": char["nome"], "data": agora.isoformat(timespec="seconds"), "seed": seed,
                 "variacoes": variacoes, "tamanho": [larg, alt], "referencia": ref["modo"] if ref else None,
                 "positivo": pos, "negativo": neg, "ficha": char.get("campos", {})}
        base.with_suffix(".json").write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
        base.with_suffix(".txt").write_text(f"POSITIVO\n{pos}\n\nNEGATIVO\n{neg}\n\nseed {seed} · {larg}×{alt}\n",
                                            encoding="utf-8")
        return base
    except OSError as e:
        print(f"[CharLab] could not save the prompt: {e}")
        return None


LLM_ARQUIVO, LLM_TIPO = "qwen3vl_4b_fp8_scaled.safetensors", "krea2"  # o mesmo codificador do Krea2 (blueprint oficial)
INSTRUCAO_LLM = (
    "You turn a character description (usually in Brazilian Portuguese) into Danbooru-style English tags for an image "
    "generator. The character is ALWAYS an adult (18 or older); never describe or imply a minor, never use the words "
    "girl/boy without 1girl/1boy, never write ages under 18. Answer with exactly three lines and nothing else:\n"
    "APARENCIA: 1girl or 1boy, adult woman or adult man, then body, skin, hair (color, length, style), eyes, face "
    "details, as comma-separated tags\n"
    "ROUPA: each clothing piece with its color, top to bottom, then shoes and accessories, as comma-separated tags\n"
    "EXPRESSAO: one word from this list that fits the personality: {expressoes}\n"
    "Use only what the description says or clearly implies; translate personality into the expression only.")


def ler_resposta_llm(texto: str) -> dict:
    """'APARENCIA: ...' / 'ROUPA: ...' / 'EXPRESSAO: ...' → dict (linhas que faltam ficam de fora)."""
    out = {}
    for linha in texto.splitlines():
        chave, _, valor = linha.partition(":")
        chave = chave.strip().upper().replace("Ê", "E").replace("Ã", "A")
        if chave in ("APARENCIA", "ROUPA", "EXPRESSAO") and valor.strip():
            out[chave.lower()] = valor.strip().strip(".")
    linhas = [x.strip().strip(".") for x in texto.splitlines() if x.strip()]
    if not out and len(linhas) >= 2:  # o Qwen às vezes devolve só as linhas, sem os rótulos: vale a ordem pedida
        out = dict(zip(("aparencia", "roupa", "expressao"), linhas))
    return out


class CharLabDescrever:
    DESCRIPTION = ("Escreva o personagem em português (aparência, roupas, personalidade, história) e o Qwen local "
                   "(o mesmo do Krea2) preenche a aparência, a roupa e a expressão da ficha. Ligue entre o Personagem e o "
                   "Gerar. O texto gerado aparece aqui e passa pela trava de segurança (só adultos).")

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "personagem": ("CHARLAB_PERSONAGEM",),
            "descricao": ("STRING", {"multiline": True, "default": "", "tooltip": "Quem é o personagem, em português: "
                          "aparência, roupas, jeito de ser. Ex.: 'mulher adulta, ruiva de cabelo curto, sardas, jaqueta "
                          "de couro preta e jeans rasgado, debochada e confiante'."}),
            "seed": ("INT", {"default": 0, "min": 0, "max": 0xFFFFFFFFFFFFFFFF, "tooltip":
                     "Número da variação do texto: outro número, outra interpretação da mesma descrição."}),
        }}

    RETURN_TYPES = ("CHARLAB_PERSONAGEM", "STRING")
    RETURN_NAMES = ("personagem", "texto")
    FUNCTION = "descrever"
    OUTPUT_NODE = True
    CATEGORY = CATEGORIA

    def descrever(self, personagem, descricao, seed):
        if not descricao.strip():
            return {"ui": {"text": ["(empty description: the sheet passes through unchanged)"]}, "result": (personagem, "")}
        seguranca.conferir({"descricao": descricao}, personagem.get("nivel_roupa", 4))
        if LLM_ARQUIVO not in lista("text_encoders"):
            raise RuntimeError(f"CharLab Describe: missing '{LLM_ARQUIVO}' in models/text_encoders "
                               f"(Comfy-Org/Krea-2 on HuggingFace).")
        from comfy_extras.nodes_textgen import TextGenerateV2
        clip = comfy_nodes.CLIPLoader().load_clip(LLM_ARQUIVO, LLM_TIPO)[0]
        expressoes = ", ".join(k for k in PRESETS["expressoes"] if not k.startswith("_"))
        amostragem = {"sampling_mode": "on", "temperature": 0.4, "top_k": 40, "top_p": 0.9, "min_p": 0.05,
                      "repetition_penalty": 1.05, "presence_penalty": 0.0, "seed": seed}
        saida = TextGenerateV2.execute(clip=clip, prompt=descricao, max_length=400, sampling_mode=amostragem,
                                       thinking=False, system_prompt=INSTRUCAO_LLM.format(expressoes=expressoes))
        texto = saida.args[0]
        campos = ler_resposta_llm(texto)
        if "aparencia" not in campos:
            raise RuntimeError(f"CharLab Describe: Qwen did not answer in the expected format:\n{texto}")
        seguranca.conferir(campos, personagem.get("nivel_roupa", 4))  # o que a LLM escreveu também passa pela trava
        novo = {**personagem, "aparencia": campos["aparencia"]}
        if campos.get("roupa"):
            novo["roupa"] = campos["roupa"]
        expr = campos.get("expressao", "").strip().lower()
        if expr in PRESETS["expressoes"] and not PRESETS["expressoes"].get(personagem.get("expressao") or "", ""):
            novo["expressao"] = expr  # só quando a ficha deixou a expressão livre
        novo["campos"] = {**personagem.get("campos", {}), "descricao": descricao, "aparencia": novo["aparencia"],
                          "roupa": novo["roupa"], "expressao": novo.get("expressao", "")}
        novo["fundo"] = escolher_fundo(personagem["campos"].get("fundo"), novo["aparencia"], roupa_final_texto(novo))
        return {"ui": {"text": [texto]}, "result": (novo, texto)}


class CharLabGerar:
    DESCRIPTION = ("Gera o personagem (imagem bruta, com pixels falsos) a partir da ficha. Depois: Tirar Fundo → Pixelar → "
                   "Salvar. Entrada opcional 'referencia': imagens de referência (nó CharLab Referência).")

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "personagem": ("CHARLAB_PERSONAGEM",),
            "seed": ("INT", {"default": 0, "min": 0, "max": 0xFFFFFFFFFFFFFFFF, "control_after_generate": True}),
            "variacoes": ("INT", {"default": 2, "min": 1, "max": 4, "tooltip": "Quantas opções gerar de uma vez."}),
        }, "optional": {
            "extra_positivo": ("STRING", {"default": "", "tooltip": "Tags a mais só nesta geração."}),
            "extra_negativo": ("STRING", {"default": ""}),
            "referencia": ("CHARLAB_REFERENCIA", {"tooltip": "Saída do CharLab Referência."}),
        }}

    RETURN_TYPES = ("IMAGE", "CHARLAB_PERSONAGEM", "STRING")
    RETURN_NAMES = ("imagem", "personagem", "prompt")
    FUNCTION = "gerar"
    CATEGORY = CATEGORIA

    def gerar(self, personagem, seed, variacoes, extra_positivo="", extra_negativo="", referencia=None):
        enq = PRESETS["enquadramentos"][personagem["enquadramento"]]
        larg, alt = tamanho_geracao(personagem, enq)
        pos, neg = prompts(personagem, extra_positivo, extra_negativo)
        denoise = 1.0
        if referencia and referencia["modo"] == "img2img":
            _, _, vae = carregar(personagem["modelo"], personagem["lora"], personagem["forca_lora"])
            lat = latente_referencia(referencia, vae, larg, alt, variacoes)
            denoise = max(0.3, 1.0 - 0.7 * referencia["forca"])
            segundo = None
        else:
            segundo = None
            if personagem.get("escala", 1.0) > 1.01 and personagem.get("segundo_passe"):  # hires fix
                b_larg, b_alt = tamanho_geracao({**personagem, "escala": 1.0}, enq)
                segundo = (larg, alt, personagem["segundo_passe"])
                lat = comfy_nodes.EmptyLatentImage().generate(b_larg, b_alt, variacoes)[0]
            else:
                lat = comfy_nodes.EmptyLatentImage().generate(larg, alt, variacoes)[0]
        img, _ = amostrar(personagem, pos, neg, lat, seed, denoise, referencia, regioes_grupo(personagem), segundo)
        salvar_prompt(personagem, pos, neg, seed, variacoes, larg, alt, referencia)
        return (img, personagem, pos)


class CharLabTirarFundo:
    DESCRIPTION = ("Máscara do personagem (1 = personagem, 0 = fundo): pela cor lisa do fundo, com o BiRefNet de reforço. "
                   "Funciona com qualquer imagem, não só as do CharLab.")

    @classmethod
    def INPUT_TYPES(cls):
        mods, cfg = com_padrao(lista("background_removal") + [SO_COR], PRESETS["fundo_padrao"])
        return {"required": {
            "imagem": ("IMAGE",),
            "modelo_fundo": (mods, cfg),
            "recorte_por_cor": ("BOOLEAN", {"default": True, "tooltip": "Fundo liso (o 'fundo' do CharLab Personagem): recorta "
                "pela cor do fundo, pixel a pixel, e guarda buracos, fios de cabelo e pontas que o BiRefNet come; o BiRefNet só "
                "tira o que está longe do personagem (sombra, sujeira). Fundo que não é liso: só o BiRefNet. Desligado: só o BiRefNet."}),
        }}

    RETURN_TYPES = ("IMAGE", "MASK", "IMAGE")
    RETURN_NAMES = ("imagem", "mascara", "previa")
    FUNCTION = "tirar"
    CATEGORY = CATEGORIA

    def tirar(self, imagem, modelo_fundo, recorte_por_cor):
        ims = tensor_para_pil(imagem)
        mascaras = mascara_fundo(ims, modelo_fundo, recorte_por_cor)
        previas = []
        for im, m in zip(ims, mascaras):
            t = Image.new("RGB", im.size, (36, 34, 44))
            t.paste(im, mask=m)
            previas.append(t)
        return (imagem, pil_para_mascara(mascaras), pil_para_tensor(previas))


class CharLabPixelar:
    DESCRIPTION = ("Transforma a imagem do modelo em pixel art de verdade: 1 pixel por bloco, limite de cores, "
                   "paleta, contorno e fundo transparente (pela máscara).")

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"imagem": ("IMAGE",), "personagem": ("CHARLAB_PERSONAGEM",)},
                "optional": {"mascara": ("MASK", {"tooltip": "Saída 'mascara' do CharLab Tirar Fundo. Sem ela, o fundo fica."}),
                             "ampliar_previa": ("INT", {"default": 4, "min": 1, "max": 12})}}

    RETURN_TYPES = ("IMAGE", "MASK", "IMAGE", "STRING")
    RETURN_NAMES = ("sprite", "alfa", "previa", "medidas")
    FUNCTION = "pixelar"
    CATEGORY = CATEGORIA

    def pixelar(self, imagem, personagem, mascara=None, ampliar_previa=4):
        if not tipo_de(personagem).get("pixelar", True):  # anime/realista: a imagem inteira, só com o fundo recortado
            ims = tensor_para_pil(imagem)
            alfa = [mascara_para_pil(mascara, i, im.size) if mascara is not None and not cenario_de(personagem)
                    else Image.new("L", im.size, 255) for i, im in enumerate(ims)]
            medidas = "\n".join(f"#{i + 1}: {im.width}×{im.height} px (not pixelated)" for i, im in enumerate(ims))
            return (imagem, pil_para_mascara(alfa), imagem, medidas)
        spec = spec_de(personagem)
        sprites, medidas = [], []
        for i, im in enumerate(tensor_para_pil(imagem)):
            # com cenário a cena inteira fica (a máscara do Tirar Fundo é ignorada)
            m = mascara_para_pil(mascara, i, im.size) if mascara is not None and not cenario_de(personagem) else None
            s = core.pixelize(im, m, spec)
            sprites.append(s)
            st = core.style_stats(s)
            medidas.append(f"#{i + 1}: {s.width}×{s.height} px, {st.cores} colors, "
                           f"{st.borda_escura:.0f}% dark outline, saturation {st.saturacao:.2f}")
        rgb, alfa = empilhar_rgba(sprites)
        return (rgb, alfa, ampliar_para_ver(sprites, ampliar_previa), "\n".join(medidas))


class CharLabCarregarSprite:
    DESCRIPTION = ("Carrega um sprite (PNG). Para o inpaint: clique com o botão direito no nó → Abrir no Editor de Máscara "
                   "e pinte só o que deve mudar. O fundo transparente salvo pelo CharLab não conta como área pintada.")

    @classmethod
    def INPUT_TYPES(cls):
        pasta = folder_paths.get_input_directory()
        arquivos = sorted(f for f in os.listdir(pasta) if os.path.isfile(os.path.join(pasta, f)))
        return {"required": {"image": (arquivos, {"image_upload": True})},
                "optional": {"area_arquivo": ("STRING", {"default": "", "tooltip":
                    "Opcional (para scripts e agentes): PNG em input/ com a área a mudar em branco. "
                    "Vazio = usar o que foi pintado no Editor de Máscara."})}}

    RETURN_TYPES = ("IMAGE", "MASK", "MASK")
    RETURN_NAMES = ("sprite", "alfa", "area_pintada")
    FUNCTION = "carregar"
    CATEGORY = CATEGORIA

    def carregar(self, image, area_arquivo=""):
        caminho = folder_paths.get_annotated_filepath(image)
        im = Image.open(caminho).convert("RGBA")
        sprite, alfa, area = separar_area(im, image)
        if area_arquivo.strip():
            externo = Image.open(folder_paths.get_annotated_filepath(area_arquivo.strip())).convert("L")
            area = externo.resize(sprite.size, Image.NEAREST).point(lambda v: 255 if v >= 128 else 0)
        return (pil_para_tensor([sprite]), pil_para_mascara([alfa]), pil_para_mascara([area]))

    @classmethod
    def IS_CHANGED(cls, image, area_arquivo=""):
        caminhos = [folder_paths.get_annotated_filepath(image)]
        if area_arquivo.strip():
            caminhos.append(folder_paths.get_annotated_filepath(area_arquivo.strip()))
        return "|".join(str(os.path.getmtime(c)) for c in caminhos if os.path.exists(c))

    @classmethod
    def VALIDATE_INPUTS(cls, image, area_arquivo=""):
        return True if folder_paths.exists_annotated_filepath(image) else f"Arquivo não encontrado: {image}"


def separar_area(im: Image.Image, nome: str) -> tuple[Image.Image, Image.Image, Image.Image]:
    """PNG → (sprite RGBA, alfa original, área pintada).
    Arquivo comum: o alfa é o original e não há área pintada. Arquivo do Editor de Máscara
    (clipspace-painted-masked-*): o editor troca o alfa pela máscara (fundo transparente + pintura), então o
    fundo original é reconhecido pelo RGB: magenta (como o CharLab Salvar grava) ou, sem magenta, preto puro."""
    arr = np.asarray(im)
    rgb = arr[..., :3]
    mascarado = arr[..., 3] < 128
    if "clipspace-painted-masked-" not in os.path.basename(nome):
        alfa = np.where(mascarado, 0, 255).astype(np.uint8)
        area = np.zeros(alfa.shape, np.uint8)
    else:
        magenta = np.all(rgb == FUNDO_MARCADO, axis=-1)
        fundo = magenta if magenta.any() else (mascarado & np.all(rgb == 0, axis=-1))
        alfa = np.where(fundo, 0, 255).astype(np.uint8)
        area = np.where(mascarado & ~fundo, 255, 0).astype(np.uint8)
    sprite = Image.fromarray(np.dstack([rgb, alfa]), "RGBA")
    return sprite, Image.fromarray(alfa, "L"), Image.fromarray(area, "L")


class CharLabInpaint:
    DESCRIPTION = ("Muda só a área pintada de um sprite (ex.: a roupa), mantendo pose, rosto, mãos e o resto pixel a pixel. "
                   "Descreva o que deve aparecer no lugar em 'novo'.")

    @classmethod
    def INPUT_TYPES(cls):
        mods, cfg = com_padrao(lista("background_removal") + [SO_COR], PRESETS["fundo_padrao"])
        return {"required": {
            "personagem": ("CHARLAB_PERSONAGEM",),
            "sprite": ("IMAGE",),
            "alfa": ("MASK",),
            "area_pintada": ("MASK",),
            "novo": ("STRING", {"multiline": True, "default": "",
                                "tooltip": "O que desenhar na área pintada (substitui a roupa da ficha)."}),
            "evitar": ("STRING", {"default": "", "tooltip": "O que não deve aparecer (ex.: a roupa antiga: vest, necktie)."}),
            "forca": ("FLOAT", {"default": 0.9, "min": 0.3, "max": 1.0, "step": 0.05,
                                "tooltip": "0,75 = guarda mais da forma antiga; 0,9 = troca de verdade."}),
            "crescer": ("INT", {"default": 1, "min": 0, "max": 6, "tooltip": "Quantos px a área pode crescer para fora da silhueta."}),
            "seed": ("INT", {"default": 0, "min": 0, "max": 0xFFFFFFFFFFFFFFFF, "control_after_generate": True}),
            "variacoes": ("INT", {"default": 2, "min": 1, "max": 4}),
            "modelo_fundo": (mods, cfg),
        }, "optional": {"ampliar_previa": ("INT", {"default": 4, "min": 1, "max": 12})}}

    RETURN_TYPES = ("IMAGE", "MASK", "IMAGE", "IMAGE")
    RETURN_NAMES = ("sprite", "alfa", "previa", "bruto")
    FUNCTION = "pintar"
    CATEGORY = CATEGORIA

    def pintar(self, personagem, sprite, alfa, area_pintada, novo, evitar, forca, crescer, seed, variacoes,
               modelo_fundo, ampliar_previa=4):
        if not tipo_de(personagem).get("pixelar", True):
            raise RuntimeError("CharLab Inpaint: only works with the sprite (pixel art) type.")
        sp = juntar_rgba(sprite, alfa, 0)
        area = mascara_para_pil(area_pintada, 0, sp.size).point(lambda v: 255 if v >= 128 else 0)
        if not area.getbbox():
            raise RuntimeError("CharLab Inpaint: nothing painted. Right-click CharLab Load Sprite → "
                               "Open in Mask Editor and paint what should change.")
        enq = PRESETS["enquadramentos"][personagem["enquadramento"]]
        fator = max(8, (personagem["grade"] or 8))
        while (sp.width * fator > enq["largura"] or sp.height * fator > enq["altura"]) and fator > 4:
            fator -= 1
        larg = max(enq["largura"], -(-sp.width * fator // 64) * 64)
        alt = max(enq["altura"], -(-sp.height * fator // 64) * 64)
        cv = core.inpaint_canvas(sp, area, fator, larg, alt, crescer)
        pos, neg = prompts(personagem, roupa=novo, extra_neg=evitar)  # confere a segurança do texto "novo" também
        model, clip, vae = carregar(personagem["modelo"], personagem["lora"], personagem["forca_lora"])
        pix = pil_para_tensor([cv.tela] * variacoes)
        lat = comfy_nodes.VAEEncode().encode(vae, pix)[0]
        lat = comfy_nodes.SetLatentNoiseMask().set_mask(lat, pil_para_mascara([cv.mascara] * variacoes))[0]
        brutos, _ = amostrar(personagem, pos, neg, lat, seed, forca)
        ims = tensor_para_pil(brutos)
        fundos = mascara_fundo(ims, modelo_fundo, False)
        paleta, bits, _ = ler_paleta(personagem["paleta"])
        sprites = [core.inpaint_merge(sp, area, im, f, cv, paleta, personagem["contorno"], bits,
                                      spec_de(personagem).detalhe)
                   for im, f in zip(ims, fundos)]
        rgb, a = empilhar_rgba(sprites)
        return (rgb, a, ampliar_para_ver(sprites, ampliar_previa), brutos)


class CharLabSalvar:
    DESCRIPTION = ("Salva os sprites como PNG transparente em output/CharLab/<nome>/ (e uma cópia ampliada para ver). "
                   "O fundo transparente vai marcado em magenta, para o inpaint reconhecer depois.")

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"sprite": ("IMAGE",), "alfa": ("MASK",)},
                "optional": {"personagem": ("CHARLAB_PERSONAGEM",),
                             "nome": ("STRING", {"default": "", "tooltip": "Vazio = nome do personagem."}),
                             "ampliado": ("INT", {"default": 4, "min": 1, "max": 12, "tooltip": "Também salva <nome>_xN.png."}),
                             "recortar": ("BOOLEAN", {"default": True, "tooltip": "Tira a sobra transparente em volta (deixa 1 px). "
                                          "Desligue no inpaint, para o sprite manter o tamanho original."})}}

    RETURN_TYPES = ()
    FUNCTION = "salvar"
    OUTPUT_NODE = True
    CATEGORY = CATEGORIA

    def salvar(self, sprite, alfa, personagem=None, nome="", ampliado=4, recortar=True):
        base = re.sub(r"[^\w\-]+", "_", nome.strip() or (personagem or {}).get("nome", "sprite")) or "sprite"
        pasta = Path(folder_paths.get_output_directory()) / "CharLab" / base
        pasta.mkdir(parents=True, exist_ok=True)
        n = 1 + max((int(m.group(1)) for f in pasta.glob(f"{base}_*.png")
                     if (m := re.fullmatch(rf"{re.escape(base)}_(\d+)\.png", f.name))), default=0)
        resultados = []
        for i in range(sprite.shape[0]):
            im = juntar_rgba(sprite, alfa, i)
            if recortar and (personagem is None or not spec_de(personagem).altura):  # tela livre: tira a sobra do lote
                im = core.crop_to_content(im, 1)
            arr = np.asarray(im).copy()
            arr[arr[..., 3] == 0, :3] = FUNDO_MARCADO
            arquivo = f"{base}_{n + i:03d}.png"
            Image.fromarray(arr, "RGBA").save(pasta / arquivo)
            if ampliado > 1 and (personagem is None or tipo_de(personagem).get("pixelar", True)):
                grande = f"{base}_{n + i:03d}_x{ampliado}.png"
                core.upscale(im, ampliado).save(pasta / grande)
                resultados.append({"filename": grande, "subfolder": f"CharLab/{base}", "type": "output"})
            else:
                resultados.append({"filename": arquivo, "subfolder": f"CharLab/{base}", "type": "output"})
        return {"ui": {"images": resultados}}


NODE_CLASS_MAPPINGS = {
    "CharLabPersonagem": CharLabPersonagem,
    "CharLabDescrever": CharLabDescrever,
    "CharLabGerar": CharLabGerar,
    "CharLabTirarFundo": CharLabTirarFundo,
    "CharLabPixelar": CharLabPixelar,
    "CharLabReferencia": CharLabReferencia,
    "CharLabGuardarBiblioteca": CharLabGuardarBiblioteca,
    "CharLabDadosTreino": CharLabDadosTreino,
    "CharLabCarregarSprite": CharLabCarregarSprite,
    "CharLabInpaint": CharLabInpaint,
    "CharLabSalvar": CharLabSalvar,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "CharLabPersonagem": "CharLab Personagem (ficha)",
    "CharLabDescrever": "CharLab Descrever (texto → ficha)",
    "CharLabGerar": "CharLab Gerar",
    "CharLabTirarFundo": "CharLab Tirar o fundo",
    "CharLabPixelar": "CharLab Virar pixel art",
    "CharLabReferencia": "CharLab Imagem de referência",
    "CharLabGuardarBiblioteca": "CharLab Guardar na Biblioteca",
    "CharLabDadosTreino": "CharLab Material de treino",
    "CharLabCarregarSprite": "CharLab Carregar Sprite",
    "CharLabInpaint": "CharLab Trocar uma parte (inpaint)",
    "CharLabSalvar": "CharLab Salvar PNG",
}

from . import nodes_ficha  # noqa: E402  (nós encadeáveis: Corpo, Roupa, Pose, Câmera, Estilo)

NODE_CLASS_MAPPINGS.update(nodes_ficha.NODES)
NODE_DISPLAY_NAME_MAPPINGS.update(nodes_ficha.NOMES)
NODE_DISPLAY_NAME_MAPPINGS["CharLabPersonagem"] = "CharLab Personagem (tudo em um)"
