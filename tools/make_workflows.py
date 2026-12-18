"""Gera os workflows prontos do CharLab a partir de uma definição só:
- example_workflows/*.json  (formato da interface: aparecem em Workflow → Procurar modelos → CharLab)
- cli/api/*.json            (formato de API: usado pelo charlab_cli.py e por agentes)

Uso: python tools/make_workflows.py
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
import importlib.util

_spec = importlib.util.spec_from_file_location("seguranca", Path(__file__).resolve().parent.parent / "charlab" / "seguranca.py")
seguranca = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(seguranca)

EXEMPLO = "charlab_exemplo.png"

CADEIA = ["CharLabCorpo", "CharLabRoupa", "CharLabPose", "CharLabCamera", "CharLabEstilo"]
# widgets na ordem em que o nó os declara (required, depois optional). "seed" ganha o controle "randomize".
WIDGETS = {
    "CharLabPersonagem": ["tipo", "nome", "biblioteca", "aparencia", "corpo", "corpo_pernas", "corpo_coxas", "corpo_bunda", "corpo_seios", "corpo_gordura", "corpo_musculos", "ver_roupa", "roupa", "nivel_roupa", "intima_tipo", "roupa_intima", "ver_pose", "pose_corpo", "objeto", "acao", "parceiro", "pose", "gesto_maos", "expressao", "ver_cena", "enquadramento", "angulo", "foco", "foco_outro", "cenario", "grupo", "companheiro_1", "companheiro_2", "outros", "ver_estilo", "estilo", "paleta", "resolucao", "fundo", "contorno", "detalhes", "negativo", "ver_modelos", "modelo", "lora", "forca_lora", "lora_extra", "forca_lora_extra", "avancado", "largura", "altura", "ocupar", "grade", "cores_max"],
    "CharLabCorpo": ["nome", "biblioteca", "aparencia", "corpo", "corpo_pernas", "corpo_coxas", "corpo_bunda", "corpo_seios", "corpo_gordura", "corpo_musculos"],
    "CharLabRoupa": ["roupa", "nivel_roupa", "intima_tipo", "roupa_intima"],
    "CharLabPose": ["pose_corpo", "objeto", "acao", "parceiro", "pose", "gesto_maos", "expressao", "cenario", "grupo", "companheiro_1", "companheiro_2", "outros"],
    "CharLabCamera": ["enquadramento", "angulo", "foco", "foco_outro", "lente", "camera", "filtro", "tom"],
    "CharLabEstilo": ["tipo", "estilo", "paleta", "resolucao", "fundo", "contorno", "detalhes", "negativo", "modelo", "lora", "forca_lora", "lora_extra", "forca_lora_extra", "avancado", "largura", "altura", "ocupar", "grade", "cores_max"],
    "CharLabGuardarBiblioteca": ["atualizar_ficha"],
    "CharLabDadosTreino": ["personagem", "lado"],
    "CheckpointLoaderSimple": ["ckpt_name"],
    "MakeTrainingDataset": ["texts"],
    "TrainLoraNode": ["batch_size", "grad_accumulation_steps", "steps", "learning_rate", "rank", "optimizer",
                      "loss_function", "seed", "training_dtype", "lora_dtype", "quantized_backward", "algorithm",
                      "gradient_checkpointing", "checkpoint_depth", "offloading", "existing_lora", "bucket_mode",
                      "bypass_mode"],
    "SaveLoRA": ["prefix", "steps"],
    "CharLabGerar": ["seed", "variacoes", "extra_positivo", "extra_negativo"],
    "CharLabDescrever": ["descricao", "seed"],
    "CharLabTirarFundo": ["modelo_fundo", "recorte_por_cor"],
    "CharLabPixelar": ["ampliar_previa"],
    "CharLabReferencia": ["modo", "forca"],
    "CharLabCarregarSprite": ["image", "area_arquivo"],
    "LoadImage": ["image"],
    "CharLabInpaint": ["novo", "evitar", "forca", "crescer", "seed", "variacoes", "modelo_fundo", "ampliar_previa"],
    "CharLabSalvar": ["nome", "ampliado", "recortar"],
    "PreviewImage": [],
}
# entradas de ligação (nome, tipo) e saídas (nome, tipo)
ENTRADAS = {
    "CharLabPersonagem": [],
    **{k: [("personagem", "CHARLAB_PERSONAGEM")] for k in CADEIA},
    "CharLabGerar": [("personagem", "CHARLAB_PERSONAGEM"), ("referencia", "CHARLAB_REFERENCIA")],
    "CharLabReferencia": [("imagem", "IMAGE")],
    "CharLabDescrever": [("personagem", "CHARLAB_PERSONAGEM")],
    "CharLabTirarFundo": [("imagem", "IMAGE")],
    "CharLabPixelar": [("imagem", "IMAGE"), ("personagem", "CHARLAB_PERSONAGEM"), ("mascara", "MASK")],
    "CharLabCarregarSprite": [],
    "LoadImage": [],
    "CharLabInpaint": [("personagem", "CHARLAB_PERSONAGEM"), ("sprite", "IMAGE"), ("alfa", "MASK"), ("area_pintada", "MASK")],
    "CharLabSalvar": [("sprite", "IMAGE"), ("alfa", "MASK"), ("personagem", "CHARLAB_PERSONAGEM")],
    "PreviewImage": [("images", "IMAGE")],
    "CharLabGuardarBiblioteca": [("personagem", "CHARLAB_PERSONAGEM"), ("imagens", "IMAGE")],
    "CharLabDadosTreino": [],
    "CheckpointLoaderSimple": [],
    "MakeTrainingDataset": [("images", "IMAGE"), ("vae", "VAE"), ("clip", "CLIP"), ("texts", "STRING", "widget")],
    "TrainLoraNode": [("model", "MODEL"), ("latents", "LATENT"), ("positive", "CONDITIONING")],
    "SaveLoRA": [("lora", "LORA_MODEL"), ("prefix", "STRING", "widget"), ("steps", "INT", "widget")],
}
SAIDAS = {
    "CharLabPersonagem": [("personagem", "CHARLAB_PERSONAGEM")],
    **{k: [("personagem", "CHARLAB_PERSONAGEM")] for k in CADEIA},
    "CharLabGerar": [("imagem", "IMAGE"), ("personagem", "CHARLAB_PERSONAGEM"), ("prompt", "STRING")],
    "CharLabTirarFundo": [("imagem", "IMAGE"), ("mascara", "MASK"), ("previa", "IMAGE")],
    "CharLabPixelar": [("sprite", "IMAGE"), ("alfa", "MASK"), ("previa", "IMAGE"), ("medidas", "STRING")],
    "CharLabReferencia": [("referencia", "CHARLAB_REFERENCIA")],
    "CharLabDescrever": [("personagem", "CHARLAB_PERSONAGEM"), ("texto", "STRING")],
    "CharLabCarregarSprite": [("sprite", "IMAGE"), ("alfa", "MASK"), ("area_pintada", "MASK")],
    "LoadImage": [("IMAGE", "IMAGE"), ("MASK", "MASK")],
    "CharLabInpaint": [("sprite", "IMAGE"), ("alfa", "MASK"), ("previa", "IMAGE"), ("bruto", "IMAGE")],
    "CharLabSalvar": [],
    "PreviewImage": [],
    "CharLabGuardarBiblioteca": [],
    "CharLabDadosTreino": [("imagens", "IMAGE"), ("legenda", "STRING"), ("prefixo", "STRING")],
    "CheckpointLoaderSimple": [("MODEL", "MODEL"), ("CLIP", "CLIP"), ("VAE", "VAE")],
    "MakeTrainingDataset": [("latents", "LATENT"), ("conditioning", "CONDITIONING")],
    "TrainLoraNode": [("lora", "LORA_MODEL"), ("loss_map", "LOSS_MAP"), ("steps", "INT")],
    "SaveLoRA": [],
}
TAMANHO = {"CharLabCorpo": [380, 560], "CharLabRoupa": [380, 340], "CharLabPose": [380, 520],
           "CharLabCamera": [380, 300], "CharLabEstilo": [380, 560],
           "CharLabPersonagem": [400, 620], "CharLabDescrever": [340, 260], "CharLabGerar": [320, 200], "CharLabTirarFundo": [300, 110],
           "CharLabPixelar": [300, 130], "CharLabReferencia": [300, 110], "CharLabCarregarSprite": [300, 360], "LoadImage": [300, 360],
           "CharLabInpaint": [360, 420], "CharLabSalvar": [320, 330], "PreviewImage": [320, 330],
           "CharLabGuardarBiblioteca": [300, 120], "CharLabDadosTreino": [300, 120], "CheckpointLoaderSimple": [320, 100],
           "MakeTrainingDataset": [300, 120], "TrainLoraNode": [340, 520], "SaveLoRA": [300, 110]}

PERSONAGEM_CORPO = {
    "nome": "garconete", "aparencia": "1girl, solo, adult woman, black hair, shoulder-length hair, long bob, "
    "hair over one eye, red eyes, expressionless, red nails",
    "roupa": "white collared shirt, black vest, black necktie, black miniskirt, black pantyhose, black high heels",
    "nivel_roupa": 4, "biblioteca": "nenhum (personagem livre)", "expressao": "da ficha (sem mudar)",
    "foco": "automático (pelo enquadramento)", "foco_outro": "", "gesto_maos": "nenhum", "tipo": "sprite (pixel art)",
    "cenario": "nenhum (fundo liso, recorta)", "companheiro_1": "nenhum", "companheiro_2": "nenhum",
    "avancado": False, "fundo": "automático (pela roupa)", "resolucao": "normal", "roupa_intima": "", "intima_tipo": "automática (pelo nível)", "pose_corpo": "da ficha (sem mudar)", "objeto": "", "grupo": "1 personagem (solo)", "outros": "",
    "angulo": "automático (pelo enquadramento)", "corpo": False, "corpo_pernas": 0.0, "corpo_coxas": 0.0,
    "corpo_bunda": 0.0, "corpo_seios": 0.0, "corpo_gordura": 0.0, "corpo_musculos": 0.0, "acao": "nenhuma", "parceiro": "",
    "ver_roupa": True, "ver_pose": True, "ver_cena": True, "ver_estilo": True, "ver_modelos": False,
    "pose": "holding tray, (empty tray:1.3), round silver serving tray, other hand on hip",
    "negativo": "drink, glass, bottle, items on tray, gloves", "enquadramento": "corpo inteiro",
    "estilo": "Retrô PC-98", "paleta": "icarusavery-256.hex", "largura": 0, "altura": 0, "ocupar": 0.92,
    "grade": 0, "cores_max": 0, "contorno": True, "modelo": "animagine-xl-4.0-opt.safetensors",
    "lora": "pixel-art-xl.safetensors", "forca_lora": 1.0,
    "lora_extra": "automática", "forca_lora_extra": 0.6, "detalhes": 0.0,
}
PERSONAGEM_BUSTO = {**PERSONAGEM_CORPO, "nome": "retrato", "enquadramento": "busto",
                    "pose": "", "expressao": "sorrindo", "negativo": "green hair, blue hair",
                    "roupa": "red jacket, white shirt, black choker",
                    "aparencia": "1girl, solo, adult woman, cat ears, (black hair:1.3), very long hair, straight hair, "
                    "blunt bangs, red eyes"}

# workflows: lista de nós (id, tipo, posição, widgets) e ligações (origem, saída, destino, entrada)
CAMERA_EXTRA = {"lente": "padrão", "camera": "padrão", "filtro": "nenhum", "tom": "natural"}
_P = {**PERSONAGEM_CORPO, **CAMERA_EXTRA}
WORKFLOWS = {
    "CharLab 1 - Create a character": {
        "nos": [
            (1, "CharLabCorpo", [0, 0], _P),
            (2, "CharLabRoupa", [400, 0], _P),
            (3, "CharLabPose", [800, 0], _P),
            (4, "CharLabCamera", [1200, 0], _P),
            (5, "CharLabEstilo", [1600, 0], _P),
            (6, "CharLabGerar", [2000, 0], {"seed": 7100, "variacoes": 2, "extra_positivo": "", "extra_negativo": ""}),
            (7, "CharLabTirarFundo", [2360, 0], {"modelo_fundo": "birefnet.safetensors", "recorte_por_cor": True}),
            (8, "CharLabPixelar", [2700, 0], {"ampliar_previa": 4}),
            (9, "CharLabSalvar", [3040, 0], {"nome": "", "ampliado": 4, "recortar": True}),
            (10, "PreviewImage", [2000, 260], {}),
        ],
        "ligacoes": [(1, "personagem", 2, "personagem"), (2, "personagem", 3, "personagem"),
                     (3, "personagem", 4, "personagem"), (4, "personagem", 5, "personagem"),
                     (5, "personagem", 6, "personagem"), (6, "imagem", 7, "imagem"), (6, "imagem", 10, "images"),
                     (7, "imagem", 8, "imagem"), (7, "mascara", 8, "mascara"), (6, "personagem", 8, "personagem"),
                     (8, "sprite", 9, "sprite"), (8, "alfa", 9, "alfa"), (5, "personagem", 9, "personagem")],
    },
    "CharLab 1b - Create (all in one node)": {
        "nos": [
            (1, "CharLabPersonagem", [0, 0], PERSONAGEM_CORPO),
            (2, "CharLabGerar", [440, 0], {"seed": 7100, "variacoes": 2, "extra_positivo": "", "extra_negativo": ""}),
            (3, "CharLabTirarFundo", [800, 0], {"modelo_fundo": "birefnet.safetensors", "recorte_por_cor": True}),
            (4, "CharLabPixelar", [1140, 0], {"ampliar_previa": 4}),
            (5, "CharLabSalvar", [1480, 0], {"nome": "", "ampliado": 4, "recortar": True}),
            (6, "PreviewImage", [440, 260], {}),
            (7, "PreviewImage", [800, 200], {}),
        ],
        "ligacoes": [(1, "personagem", 2, "personagem"), (2, "imagem", 3, "imagem"), (2, "imagem", 6, "images"),
                     (3, "imagem", 4, "imagem"), (3, "mascara", 4, "mascara"), (3, "previa", 7, "images"),
                     (2, "personagem", 4, "personagem"), (4, "sprite", 5, "sprite"), (4, "alfa", 5, "alfa"),
                     (1, "personagem", 5, "personagem")],
    },
    "CharLab 2 - Inpaint (change outfit)": {
        "nos": [
            (1, "CharLabPersonagem", [0, 0], PERSONAGEM_CORPO),
            (2, "CharLabCarregarSprite", [0, 680], {"image": EXEMPLO, "area_arquivo": ""}),
            (3, "CharLabInpaint", [440, 0], {"novo": "(classic maid outfit:1.3), black maid dress, long sleeves, "
                                           "(white frilled apron:1.2), white collar, white thighhighs, black mary janes",
                                           "evitar": "vest, necktie, collared shirt, pantyhose", "forca": 0.9,
                                           "crescer": 1, "seed": 31000, "variacoes": 2,
                                           "modelo_fundo": "birefnet.safetensors", "ampliar_previa": 4}),
            (4, "CharLabSalvar", [840, 0], {"nome": "", "ampliado": 4, "recortar": False}),
            (5, "PreviewImage", [840, 380], {}),
        ],
        "ligacoes": [(1, "personagem", 3, "personagem"), (2, "sprite", 3, "sprite"), (2, "alfa", 3, "alfa"),
                     (2, "area_pintada", 3, "area_pintada"), (3, "sprite", 4, "sprite"), (3, "alfa", 4, "alfa"),
                     (1, "personagem", 4, "personagem"), (3, "bruto", 5, "images")],
    },
    "CharLab 3 - Remove background and pixelate": {
        "nos": [
            (1, "LoadImage", [0, 0], {"image": EXEMPLO}),
            (2, "CharLabPersonagem", [0, 400], {**PERSONAGEM_CORPO, "nome": "recorte"}),
            (3, "CharLabTirarFundo", [440, 0], {"modelo_fundo": "birefnet.safetensors", "recorte_por_cor": True}),
            (4, "CharLabPixelar", [780, 0], {"ampliar_previa": 4}),
            (5, "CharLabSalvar", [1120, 0], {"nome": "", "ampliado": 4, "recortar": True}),
            (6, "PreviewImage", [440, 200], {}),
        ],
        "ligacoes": [(1, "IMAGE", 3, "imagem"), (3, "imagem", 4, "imagem"), (3, "mascara", 4, "mascara"),
                     (2, "personagem", 4, "personagem"), (4, "sprite", 5, "sprite"), (4, "alfa", 5, "alfa"),
                     (2, "personagem", 5, "personagem"), (3, "previa", 6, "images")],
    },
    "CharLab 4 - Create from a reference image": {
        "nos": [
            (1, "LoadImage", [0, 0], {"image": EXEMPLO}),
            (2, "CharLabReferencia", [0, 400], {"modo": "img2img", "forca": 0.6}),
            (3, "CharLabPersonagem", [340, 0], PERSONAGEM_CORPO),
            (4, "CharLabGerar", [780, 0], {"seed": 7200, "variacoes": 2, "extra_positivo": "", "extra_negativo": ""}),
            (5, "CharLabTirarFundo", [1140, 0], {"modelo_fundo": "birefnet.safetensors", "recorte_por_cor": True}),
            (6, "CharLabPixelar", [1480, 0], {"ampliar_previa": 4}),
            (7, "CharLabSalvar", [1820, 0], {"nome": "", "ampliado": 4, "recortar": True}),
            (8, "PreviewImage", [780, 260], {}),
        ],
        "ligacoes": [(1, "IMAGE", 2, "imagem"), (2, "referencia", 4, "referencia"), (3, "personagem", 4, "personagem"),
                     (4, "imagem", 5, "imagem"), (4, "imagem", 8, "images"), (5, "imagem", 6, "imagem"),
                     (5, "mascara", 6, "mascara"), (4, "personagem", 6, "personagem"), (6, "sprite", 7, "sprite"),
                     (6, "alfa", 7, "alfa"), (3, "personagem", 7, "personagem")],
    },
    "CharLab 5 - Train a character": {
        "nos": [
            (1, "CharLabDadosTreino", [0, 0], {"personagem": "(escolha)", "lado": 768}),
            (2, "CheckpointLoaderSimple", [0, 200], {"ckpt_name": "animagine-xl-4.0-opt.safetensors"}),
            (3, "MakeTrainingDataset", [380, 0], {"texts": ""}),
            (4, "TrainLoraNode", [720, 0], {"batch_size": 1, "grad_accumulation_steps": 1, "steps": 400,
                                            "learning_rate": 0.0002, "rank": 16, "optimizer": "AdamW",
                                            "loss_function": "MSE", "seed": 0, "training_dtype": "bf16",
                                            "lora_dtype": "bf16", "quantized_backward": False, "algorithm": "LoRA",
                                            "gradient_checkpointing": True, "checkpoint_depth": 1, "offloading": False,
                                            "existing_lora": "[None]", "bucket_mode": False, "bypass_mode": False}),
            (5, "SaveLoRA", [1100, 0], {"prefix": "loras/charlab/personagem", "steps": 400}),
        ],
        "ligacoes": [(1, "imagens", 3, "images"), (2, "VAE", 3, "vae"), (2, "CLIP", 3, "clip"),
                     (1, "legenda", 3, "texts"), (2, "MODEL", 4, "model"), (3, "latents", 4, "latents"),
                     (3, "conditioning", 4, "positive"), (4, "lora", 5, "lora"), (1, "prefixo", 5, "prefix"),
                     (4, "steps", 5, "steps")],
    },
    "CharLab 6 - Create for the library": {
        "nos": [
            (1, "CharLabPersonagem", [0, 0], {**PERSONAGEM_CORPO, "nome": "minha personagem", "pose": "",
                                            "aparencia": "1girl, solo, adult woman, long silver hair, blue eyes, "
                                                         "mole under eye, tall",
                                            "roupa": "black turtleneck, long coat, jeans, boots",
                                            "negativo": ""}),
            (2, "CharLabGerar", [440, 0], {"seed": 4242, "variacoes": 4, "extra_positivo": "", "extra_negativo": ""}),
            (3, "PreviewImage", [800, 0], {}),
            (4, "CharLabGuardarBiblioteca", [440, 260], {"atualizar_ficha": True}),
        ],
        "ligacoes": [(1, "personagem", 2, "personagem"), (2, "imagem", 3, "images"), (2, "imagem", 4, "imagens"),
                     (2, "personagem", 4, "personagem")],
    },
    "CharLab 7 - Create from a description": {
        "nos": [
            (1, "CharLabPersonagem", [0, 0], {**PERSONAGEM_CORPO, "nome": "pela descricao", "pose": "",
                                                    "negativo": ""}),
            (2, "CharLabDescrever", [440, 0], {"descricao": "Mulher adulta de uns 30 anos, ruiva de cabelo curto "
                                                     "e sardas, olhos verdes. Usa jaqueta de couro preta, camiseta branca, "
                                                     "jeans rasgado e coturnos. Debochada e confiante.", "seed": 1}),
            (3, "CharLabGerar", [820, 0], {"seed": 7300, "variacoes": 2, "extra_positivo": "", "extra_negativo": ""}),
            (4, "CharLabTirarFundo", [1180, 0], {"modelo_fundo": "birefnet.safetensors", "recorte_por_cor": True}),
            (5, "CharLabPixelar", [1520, 0], {"ampliar_previa": 4}),
            (6, "CharLabSalvar", [1860, 0], {"nome": "", "ampliado": 4, "recortar": True}),
            (7, "PreviewImage", [820, 260], {}),
        ],
        "ligacoes": [(1, "personagem", 2, "personagem"), (2, "personagem", 3, "personagem"), (3, "imagem", 4, "imagem"),
                     (3, "imagem", 7, "images"), (4, "imagem", 5, "imagem"), (4, "mascara", 5, "mascara"),
                     (3, "personagem", 5, "personagem"), (5, "sprite", 6, "sprite"), (5, "alfa", 6, "alfa"),
                     (2, "personagem", 6, "personagem")],
    },
    # só para a CLI/agentes: gera um busto (retrato quadrado)
    "_api_busto": {
        "nos": [
            (1, "CharLabPersonagem", [0, 0], PERSONAGEM_BUSTO),
            (2, "CharLabGerar", [440, 0], {"seed": 9100, "variacoes": 2, "extra_positivo": "", "extra_negativo": ""}),
            (3, "CharLabTirarFundo", [800, 0], {"modelo_fundo": "birefnet.safetensors", "recorte_por_cor": True}),
            (4, "CharLabPixelar", [1140, 0], {"ampliar_previa": 4}),
            (5, "CharLabSalvar", [1480, 0], {"nome": "", "ampliado": 4, "recortar": True}),
        ],
        "ligacoes": [(1, "personagem", 2, "personagem"), (2, "imagem", 3, "imagem"), (3, "imagem", 4, "imagem"),
                     (3, "mascara", 4, "mascara"), (2, "personagem", 4, "personagem"), (4, "sprite", 5, "sprite"),
                     (4, "alfa", 5, "alfa"), (1, "personagem", 5, "personagem")],
    },
}
NOTAS = {
    'CharLab 7 - Create from a description': 'Describe your character in CharLab Describe, in your own words. A local Qwen model fills appearance, outfit and expression. Pick the type (sprite, anime, realistic) and press Run.',
    'CharLab 1 - Create a character': '1 Character → 2 Outfit → 3 Pose and scene → 4 Camera → 5 Style → Generate. Fill left to right (only what you want) and press Run. Images: output/CharLab/<name>/. New seed = new variation. Help: CharLab tab, left sidebar.',
    'CharLab 1b - Create (all in one node)': '1) Fill CharLab Character.  2) Run.  3) Images are in output/CharLab/<name>/. Change the seed for other options.',
    'CharLab 2 - Inpaint (change outfit)': "1) Upload the sprite in CharLab Load Sprite.  2) Right-click the node → Open in Mask Editor and paint only what changes.  3) Write it in 'new'.  4) Run. Everything else stays identical.",
    'CharLab 3 - Remove background and pixelate': 'Load any image: CharLab removes the background and turns it into pixel art with the palette chosen in CharLab Character.',
    'CharLab 5 - Train a character': "Pick the character in CharLab Training data (10 to 20 good images in the library: workflow 6). Run trains its LoRA (about 1 h on an RTX 3060). Then pick it in 'saved character'.",
    'CharLab 6 - Create for the library': 'Describe the character and Run a few times with different seeds: images go to the library. Delete the ones that do not look like it (CharLab tab → Library). With 10 to 20 good ones, use workflow 5.',
    'CharLab 4 - Create from a reference image': "Load a reference image you have the right to use. CharLab Reference image: img2img (nothing to install) or ip-adapter (needs ComfyUI_IPAdapter_plus); 'strength' = how much it counts. Then Run.",
}


# campos de texto que o workflow do ComfyUI abre vazios (o usuário escreve o próprio personagem)
EM_BRANCO = {"nome", "aparencia", "roupa", "pose", "negativo", "objeto", "outros", "roupa_intima", "parceiro", "foco_outro",
             "novo", "evitar", "descricao", "area_arquivo"}




def ui(nome: str, wf: dict) -> dict:
    nos, ligs = wf["nos"], wf["ligacoes"]
    tipo = {i: t for i, t, _, _ in nos}
    links = []
    entradas_por_no: dict[int, dict[str, int]] = {}
    saidas_por_no: dict[int, dict[str, list[int]]] = {}
    for k, (o, so, d, ed) in enumerate(ligs, start=1):
        slot_o = [n for n, _ in SAIDAS[tipo[o]]].index(so)
        slot_d = [e[0] for e in ENTRADAS[tipo[d]]].index(ed)
        t = SAIDAS[tipo[o]][slot_o][1]
        links.append([k, o, slot_o, d, slot_d, t])
        entradas_por_no.setdefault(d, {})[ed] = k
        saidas_por_no.setdefault(o, {}).setdefault(so, []).append(k)
    out_nos = []
    for ordem, (i, t, pos, w) in enumerate(nos):
        vals = []
        for nomew in WIDGETS[t]:
            vals.append("" if nomew in EM_BRANCO else w[nomew])  # o workflow abre limpo; o exemplo preenchido fica só na API da CLI
            if nomew == "seed":
                vals.append("randomize")
        if "image" in WIDGETS[t]:  # o botão de upload vem depois de todos os campos do nó
            vals.append("image")
        out_nos.append({
            "id": i, "type": t, "pos": pos, "size": TAMANHO[t], "flags": {}, "order": ordem, "mode": 0,
            "inputs": [{"name": e[0], "type": e[1], "link": entradas_por_no.get(i, {}).get(e[0]),
                        **({"widget": {"name": e[0]}} if len(e) > 2 else {})} for e in ENTRADAS[t]],
            "outputs": [{"name": n, "type": ty, "links": saidas_por_no.get(i, {}).get(n, []), "slot_index": s}
                        for s, (n, ty) in enumerate(SAIDAS[t])],
            "properties": {"Node name for S&R": t}, "widgets_values": vals,
        })
    nota_id = max(i for i, *_ in nos) + 1
    if nome in NOTAS:
        out_nos.append({"id": nota_id, "type": "Note", "pos": [0, -200], "size": [700, 120], "flags": {},
                        "order": len(out_nos), "mode": 0, "inputs": [], "outputs": [],
                        "properties": {}, "widgets_values": [NOTAS[nome]]})
    return {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, "charlab/" + nome)), "revision": 0,
            "last_node_id": nota_id, "last_link_id": len(links), "nodes": out_nos, "links": links,
            "groups": [], "config": {}, "extra": {"ds": {"scale": 0.8, "offset": [60, 260]}}, "version": 0.4}


def api(wf: dict) -> dict:
    nos, ligs = wf["nos"], wf["ligacoes"]
    tipo = {i: t for i, t, _, _ in nos}
    out = {}
    for i, t, _, w in nos:
        if t == "PreviewImage":
            continue
        out[str(i)] = {"class_type": t, "inputs": {k: v for k, v in w.items() if t not in CADEIA or k in WIDGETS[t]}}
    for o, so, d, ed in ligs:
        if str(d) in out:
            out[str(d)]["inputs"][ed] = [str(o), [n for n, _ in SAIDAS[tipo[o]]].index(so)]
    for v in out.values():  # TrainLoraNode: o controle da seed não vai na API
        v["inputs"].pop("control_after_generate", None)
    return out


def main() -> None:
    (RAIZ / "example_workflows").mkdir(exist_ok=True)
    (RAIZ / "cli" / "api").mkdir(parents=True, exist_ok=True)
    for nome, wf in WORKFLOWS.items():
        if not nome.startswith("_"):
            (RAIZ / "example_workflows" / f"{nome}.json").write_text(
                json.dumps(ui(nome, wf), ensure_ascii=False, indent=1), encoding="utf-8")
        chave = {"CharLab 1 - Create a character": "cadeia", "CharLab 1b - Create (all in one node)": "criar", "CharLab 2 - Inpaint (change outfit)": "inpaint",
                 "CharLab 3 - Remove background and pixelate": "fundo", "CharLab 4 - Create from a reference image": "referencia",
                 "CharLab 5 - Train a character": "treinar", "CharLab 6 - Create for the library": "biblioteca",
                 "CharLab 7 - Create from a description": "descrever", "_api_busto": "busto"}[nome]
        (RAIZ / "cli" / "api" / f"{chave}.json").write_text(json.dumps(api(wf), ensure_ascii=False, indent=1),
                                                            encoding="utf-8")
        print("ok", nome)


if __name__ == "__main__":
    main()
