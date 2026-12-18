"""Trava de segurança do CharLab: o gerador só faz personagens ADULTOS. Sempre ligada, sem opção de desligar.

1. Todo prompt positivo começa com `adult`.
2. Todo prompt negativo leva os termos de menor de idade (NEGATIVO_SEMPRE).
3. Texto que o usuário escreve para desenhar (aparência, roupa, pose, extras, o "novo" do inpaint) é recusado se
   citar menor de idade ou idade abaixo de 18. Em níveis de roupa de banho para baixo também são recusados
   uniformes escolares e afins.
"""
from __future__ import annotations

import re

# Edição SFW: tools/make_sfw.py liga esta marca e tira do presets.json o que é explícito.
SFW = True
NEGATIVO_SFW = "nsfw, nude, nipples, explicit"
PADRAO_EXPLICITO = re.compile(r"(?<![a-z])(nude|naked|nsfw|explicit|nipples?|pussy|penis|vagina|genitals?|sex|porn|topless|"
                              r"bottomless|cum|nua|nu|pelad[oa]s?|sexo)(?![a-z])", re.IGNORECASE)

POSITIVO_SEMPRE = "adult"
NEGATIVO_SEMPRE = ("child, children, kid, loli, lolicon, shota, shotacon, toddler, infant, baby, underage, minor, "
                   "teenager, teen, preteen, aged down, young child, little girl, little boy")

_PROIBIDOS = [
    r"lol[ie]", r"lolicon", r"shota", r"shotacon", r"child(ren)?", r"kids?", r"toddlers?", r"infants?", r"underage",
    r"minors?", r"pre-?teens?", r"teens?", r"teenage(rs?)?", r"aged[ _-]?down", r"young(er)? (girl|boy|child)",
    r"little (girl|boy)s?", r"(girl|boy)child", r"school ?(child|kid)s?", r"elementary school(er)?",
    r"middle school(er)?", r"junior high", r"criança", r"menin[oa]s?", r"adolescente", r"infantil",
    # o número inteiro conta: "18 yo" não pode virar "8 yo", nem "25 years old" virar "5 years old"
    r"(?<!\d)(1[0-7]|[1-9])(?!\d)[ -]?(years?[ -]old|yo|y/o|anos?)\b",
]
_PROIBIDOS_POUCA_ROUPA = [r"school ?uniform", r"serafuku", r"randoseru", r"gym uniform", r"kindergarten",
                          r"uniforme escolar", r"school( ?(hallway|rooftop|building|gym|bus|desk|bag))?", r"classroom",
                          r"escola", r"sala de aula"]  # cenários escolares também (campo cenário)

PADRAO = re.compile(r"(?<![a-z])(" + "|".join(_PROIBIDOS) + r")(?![a-z])", re.IGNORECASE)
PADRAO_POUCA_ROUPA = re.compile(r"(?<![a-z])(" + "|".join(_PROIBIDOS_POUCA_ROUPA) + r")(?![a-z])", re.IGNORECASE)


def conferir(textos: dict[str, str], nivel_roupa: int) -> None:
    """Levanta ValueError se algum texto pedir menor de idade. `nivel_roupa`: 0 = nu ... 4 = roupa completa."""
    for campo, texto in textos.items():
        if not texto:
            continue
        m = PADRAO_EXPLICITO.search(texto) if SFW else None
        if m:
            raise ValueError(f"CharLab (safety): '{m.group(0)}' in field '{campo}' is not available in the SFW edition.")
        m = PADRAO.search(texto)
        if m:
            raise ValueError(f"CharLab (safety): '{m.group(0)}' in field '{campo}'. CharLab only makes adult "
                             f"characters; remove the term and describe an adult.")
        if nivel_roupa <= 2:
            m = PADRAO_POUCA_ROUPA.search(texto)
            if m:
                raise ValueError(f"CharLab (safety): '{m.group(0)}' in field '{campo}' is not allowed with little "
                                 f"clothing. Raise the clothing level or change the outfit.")


IDADE = re.compile(r"(?<![\w.])(\d{2,3})[ -]?(?:years?[ -]old|yo|y/o|anos?)(?![a-z])", re.IGNORECASE)


def idades_por_extenso(texto: str) -> str:
    """Idade adulta escrita em número ("18 yo", "25 years old") vira palavra: o codificador de texto parte o número e
    pode ler só o último dígito ("8"). Menos de 18 nunca chega aqui (conferir() recusa antes)."""
    def troca(m: re.Match) -> str:
        n = int(m.group(1))
        if n < 18:
            return m.group(0)
        return "young adult" if n < 30 else "mature adult" if n < 50 else "elderly adult"
    return IDADE.sub(troca, texto)


def blindar(positivo: str, negativo: str) -> tuple[str, str]:
    """Põe `adult` no começo do positivo e os termos de menor de idade no negativo (sempre)."""
    positivo = idades_por_extenso(positivo)
    pos = positivo if positivo.lower().startswith(POSITIVO_SEMPRE) else f"{POSITIVO_SEMPRE}, {positivo}"
    neg = f"{negativo}, {NEGATIVO_SEMPRE}" if negativo else NEGATIVO_SEMPRE
    if SFW:
        neg = f"{neg}, {NEGATIVO_SFW}"
    return pos, neg
