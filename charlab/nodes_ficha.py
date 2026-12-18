"""Nós encadeáveis da ficha: Corpo → Roupa → Pose → Câmera → Estilo → Gerar.

Cada nó recebe a ficha do anterior (opcional), troca só os seus campos e devolve a ficha inteira. Por baixo, quem monta a
ficha é o CharLabPersonagem.criar (uma regra só, a mesma trava de segurança); a ficha guarda em 'campos' o que foi
preenchido, e é isso que o próximo nó herda. Faltou um elo na cadeia? Valem os padrões do nó 'tudo em um'.
"""
from __future__ import annotations

from .nodes import CATEGORIA, CharLabPersonagem, CONTROLES_CORPO, opcoes

GRUPOS = {
    "Corpo": ["nome", "biblioteca", "aparencia", "corpo", *CONTROLES_CORPO],
    "Roupa": ["roupa", "nivel_roupa", "intima_tipo", "roupa_intima", "expor"],
    "Pose": ["pose_corpo", "objeto", "acao", "parceiro", "papel", "pose", "gesto_maos", "expressao", "cenario", "grupo",
             "companheiro_1", "companheiro_2", "outros"],
    "Camera": ["enquadramento", "angulo", "foco", "foco_outro"],  # + lente, camera, filtro, tom
    "Estilo": ["tipo", "estilo", "paleta", "resolucao", "fundo", "contorno", "detalhes", "negativo", "modelo", "lora",
               "forca_lora", "lora_extra", "forca_lora_extra", "avancado", "largura", "altura", "ocupar", "grade",
               "cores_max"],
}
EXTRAS_CAMERA = {
    "lente": ("lentes", "Lente: muda a perspectiva e o desfoque (grande angular, teleobjetiva, macro...)."),
    "camera": ("cameras", "Câmera que tirou a foto (celular, profissional, polaroid...). Faz mais efeito no tipo realista."),
    "filtro": ("filtros", "Filtro de cor ou luz. Preto e branco e sépia tiram a cor e brigam com paletas de pixel art."),
    "tom": ("tons", "Tom geral das cores (quente, frio, vívido, pastel)."),
}
DESCRICOES = {
    "Corpo": "Passo 1: quem é o personagem (nome, aparência e corpo). Começa a cadeia: ligue a saída no nó Roupa.",
    "Roupa": "Passo 2: o que ele veste, a quantidade de roupa e a roupa de baixo. Só adultos (trava de segurança sempre ligada).",
    "Pose": "Passo 3: pose, ação, expressão, cenário e outros personagens na cena.",
    "Camera": "Passo 4: enquadramento, ângulo, foco, lente, câmera, filtro e tom de cor.",
    "Estilo": "Passo 5: tipo de imagem (sprite, anime, realista), estilo, paleta, resolução, modelo e LoRAs. Ligue no CharLab Gerar.",
}


def _todos() -> dict:
    return CharLabPersonagem.INPUT_TYPES()["required"]


def padroes() -> dict:
    """Os valores de um nó 'tudo em um' recém-criado (o default de cada campo, ou o primeiro item do menu)."""
    valores = {}
    for nome, spec in _todos().items():
        tipo, cfg = spec[0], (spec[1] if len(spec) > 1 else {})
        valores[nome] = cfg.get("default", tipo[0] if isinstance(tipo, list) else None)
    return valores


def _classe(chave: str):
    nomes = GRUPOS[chave]
    extras = EXTRAS_CAMERA if chave == "Camera" else {}

    class No:
        DESCRIPTION = DESCRICOES[chave]
        RETURN_TYPES = ("CHARLAB_PERSONAGEM",)
        RETURN_NAMES = ("personagem",)
        FUNCTION = "aplicar"
        CATEGORY = CATEGORIA
        CAMPOS = nomes + list(extras)

        @classmethod
        def INPUT_TYPES(cls):
            todos = _todos()
            req = {k: todos[k] for k in nomes if k in todos}  # a edição SFW tira campos
            for k, (menu, dica) in extras.items():
                req[k] = (opcoes(menu), {"tooltip": dica})
            return {"required": req, "optional": {"personagem": ("CHARLAB_PERSONAGEM", {
                "tooltip": "Ficha do nó anterior da cadeia. Sem ligação, valem os padrões."})}}

        def aplicar(self, personagem=None, **meus):
            entradas = {**padroes(), **(personagem or {}).get("campos", {}), **meus}
            return (CharLabPersonagem().criar(**entradas)[0],)

    No.__name__ = f"CharLab{chave}"
    return No


NODES = {f"CharLab{k}": _classe(k) for k in GRUPOS}
NOMES = {
    "CharLabCorpo": "CharLab 1 · Personagem (corpo)",
    "CharLabRoupa": "CharLab 2 · Roupa",
    "CharLabPose": "CharLab 3 · Pose e cena",
    "CharLabCamera": "CharLab 4 · Câmera",
    "CharLabEstilo": "CharLab 5 · Estilo e modelos",
}
