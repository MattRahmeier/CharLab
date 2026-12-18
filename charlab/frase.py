"""Prompt em linguagem natural para modelos que leem frases (Krea2), montado por regra a partir das mesmas tags dos
presets: sem LLM, previsível. Termos de pessoa são sempre adultos e sem ambiguidade (woman/man, nunca girl/boy)."""
from __future__ import annotations

import re

# tags que só fazem sentido no Animagine (qualidade, classificação, estilo de anime/pixel): somem
DESCARTAR = {"solo", "solo focus", "masterpiece", "high score", "great score", "absurdres", "best quality",
             "pixel art", "clean pixel art", "detailed pixel art", "retro artstyle", "1990s (style)", "flat colors",
             "dark outline", "cel shading", "soft shading", "limited palette", "anime coloring", "explicit",
             "sensitive", "nsfw", "questionable", "general", "multiple girls", "multiple boys", "symmetrical face",
             "straight-on", "uncensored"}

# tags Danbooru → como uma pessoa diria (o resto passa como está: o Krea2 entende listas curtas)
PARA_FRASE = {
    "looking at viewer": "looking at the camera", "facing viewer": "facing the camera",
    "front view": "front view", "from front": "front view", "from side": "side view", "profile": "in profile",
    "from behind": "seen from behind", "back view": "seen from behind", "from above": "high angle shot from above",
    "from below": "low angle shot from below", "from directly above": "top-down shot from directly above",
    "high angle": "high angle", "low angle": "low angle", "dutch angle": "tilted dutch angle",
    "fisheye": "fisheye lens", "foreshortening": "strong perspective foreshortening", "pov": "first-person point of view",
    "full body": "full body shot, head to toe in frame", "cowboy shot": "medium shot from mid-thigh up",
    "upper body": "upper body shot", "lower body": "lower body shot", "portrait": "close portrait",
    "close-up": "close-up", "face focus": "focus on the face", "simple background": "plain studio backdrop",
    "plain background": "", "white background": "plain white backdrop", "grey background": "plain grey backdrop",
    "solid grey background": "", "indoors": "", "outdoors": "", "selfie": "selfie taken with a phone at arm's length",
    "arm extended": "", "reaching towards viewer": "", "contrapposto": "relaxed contrapposto stance",
    "hands on hips": "hands on hips", "v": "making a peace sign",
    "smile": "smiling", "closed mouth": "mouth closed", "open mouth": "mouth open", "blush": "blushing",
    "wide shot": "wide shot", "very wide shot": "", "eye level": "camera at eye level",
}

CONTAGEM = re.compile(r"^(\d)(girl|boy|other)s?$")
NUMEROS = {1: "an", 2: "two", 3: "three", 4: "four"}


def limpa(tag: str) -> str:
    return re.sub(r"[()]|:[\d.]+", "", tag).strip()


def sem_ambiguidade(texto: str) -> str:
    """girl/boy viram woman/man (o modelo não pode ler 'girl' como criança)."""
    texto = re.sub(r"\bgirls\b", "women", texto, flags=re.IGNORECASE)
    texto = re.sub(r"\bgirl\b", "woman", texto, flags=re.IGNORECASE)
    texto = re.sub(r"\bboys\b", "men", texto, flags=re.IGNORECASE)
    return re.sub(r"\bboy\b", "man", texto, flags=re.IGNORECASE)


def natural(texto: str) -> list[str]:
    """Lista de tags → pedaços em linguagem natural (sem pesos, sem tags de anime, sem repetir)."""
    out: list[str] = []
    for t in texto.split(","):
        t = limpa(t)
        k = t.lower()
        if not t or k in DESCARTAR or CONTAGEM.match(k):
            continue
        t = PARA_FRASE.get(k, t)
        if t and t not in out:
            out.append(sem_ambiguidade(t))
    return out


def sujeito(aparencia: str) -> str:
    """Quem aparece, pela contagem Danbooru (1girl, 2girls, 1boy...): sempre como adultos."""
    mulheres = homens = 0
    for t in aparencia.split(","):
        m = CONTAGEM.match(limpa(t).lower())
        if m:
            n = int(m.group(1))
            if m.group(2) == "girl":
                mulheres += n
            elif m.group(2) == "boy":
                homens += n
    partes = []
    if mulheres:
        partes.append("an adult woman" if mulheres == 1 else f"{NUMEROS.get(mulheres, mulheres)} adult women")
    if homens:
        partes.append("an adult man" if homens == 1 else f"{NUMEROS.get(homens, homens)} adult men")
    return " and ".join(partes) or "an adult person"


# o que a roupa cobre, por nível (4 completa ... 1 íntima). O Krea2 roda com cfg 1–1,5, então o negativo quase não pesa: a cobertura precisa estar escrita no positivo (teste real 02/12/2026)
COBERTURA = {4: "fully clothed, the outfit covers the chest, torso, hips and groin, with underwear underneath",
             3: "clothed, the outfit covers the chest and hips",
             2: "the swimwear covers the chest and groin",
             1: "the underwear covers the chest and groin"}


# o que o modelo precisa ler primeiro: idade, tipo de corpo e cabelo. O Turbo (destilado) pesa o começo da frase e
# ignorava 'forty eight years old, voluptuous' no meio de uma lista longa (teste real 02/12/2026: saiu magra e jovem)
PRINCIPAL = re.compile(r"years? old|\bage[sd]?\b|mature|middle-aged|elderly|old (woman|man)|in (her|his) \w+ties|"
                       r"curv|voluptuous|chubby|\bfat\b|plump|plus-size|bbw|full figure|thick|wide hips|huge|large|"
                       r"big|slender|slim|petite|skinny|muscular|athletic|tall|short|belly|breasts|\bass\b|thighs|hair\b",
                       re.IGNORECASE)


DEZENAS = {"twenty": "young adult, in {p} twenties", "thirty": "in {p} thirties", "forty": "middle-aged, in {p} forties",
           "fifty": "middle-aged, in {p} fifties", "sixty": "older, in {p} sixties", "seventy": "elderly, in {p} seventies",
           "eighty": "elderly, in {p} eighties", "ninety": "elderly, in {p} nineties"}
IDADE_EXTENSO = re.compile(r"\b(" + "|".join(DEZENAS) + r")(?:[- ](?:one|two|three|four|five|six|seven|eight|nine))?"
                           r"[- ]years?[- ]old\b", re.IGNORECASE)
GORDO = re.compile(r"\b(chubby|fat|plump|bbw|belly|full figure|overweight)\b", re.IGNORECASE)


def idade_e_porte(pedacos: list[str], homem: bool) -> list[str]:
    """'forty eight years old' → 'middle-aged, in her forties'; corpo gordo ganha 'plus-size' (o Turbo entende melhor)."""
    pron = "his" if homem else "her"
    out = []
    for x in pedacos:
        m = IDADE_EXTENSO.search(x)
        out.append(DEZENAS[m.group(1).lower()].format(p=pron) if m else x)
    if any(GORDO.search(x) for x in out) and "plus-size" not in out:
        out.insert(0, "plus-size")
    return out


def montar(estilo: str, aparencia: str, corpo: str, roupa: str, outros: list[str], pose: str, camera: str,
           fundo: str, nivel_roupa: int = 4, cobertura: str = "") -> str:
    """Frase final: estilo. Quem, vestindo a roupa. Aparência + corpo. Outros personagens. Pose/ação. Câmera. Lugar.

    A roupa vem logo depois do sujeito: atrás de uma lista longa de corpo (seios, quadril, coxas) ela perdia para o
    corpo e saía só no capuz e nas mangas."""
    def junta(texto: str) -> str:
        return ", ".join(natural(texto))

    frases = [junta(estilo)]
    quem = sujeito(aparencia)
    pedacos = [x for x in dict.fromkeys(natural(aparencia) + natural(corpo)) if x.lower() not in ("adult woman", "adult man")]
    pedacos = idade_e_porte(pedacos, "man" in quem and "woman" not in quem)
    chave = [x for x in pedacos if PRINCIPAL.search(x) or x == "plus-size" or " in h" in x]
    resto = [x for x in pedacos if x not in chave]
    vestido = junta(roupa) if nivel_roupa > 0 else ""
    inicio = ", ".join([f"{quem[0].upper()}{quem[1:]}"] + chave)
    cobre = cobertura or COBERTURA.get(nivel_roupa, "")  # a ação pode trocar a cobertura
    frases.append(inicio + (f", wearing {vestido}, {cobre}".rstrip(", ") if vestido else ""))
    if resto:
        frases.append("Details: " + ", ".join(resto))
    if nivel_roupa <= 0 and junta(roupa):
        frases.append(junta(roupa)[0].upper() + junta(roupa)[1:])
    for i, o in enumerate(outros):
        frases.append(f"{'Next to' if i == 0 else 'Also'} {sujeito(o)}: {junta(o)}")
    for parte in (pose, camera, fundo):
        if junta(parte):
            frases.append(junta(parte)[0].upper() + junta(parte)[1:])
    return ". ".join(f for f in frases if f) + "."
