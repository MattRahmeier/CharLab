"""Núcleo do CharLab: funções puras (Pillow + numpy; scipy só no recorte por cor), sem ComfyUI.

Saída de modelos com LoRA de pixel art = "pixels falsos" (blocos de ~8 px, com ruído). Aqui eles viram
pixel art de verdade: um pixel por bloco, paleta fixa (opcional), contorno escuro e fundo transparente.
"""
from __future__ import annotations

import colorsys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image

# ---------------------------------------------------------------- paleta


def srgb_to_lab(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
    def lin(c: float) -> float:
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(v) for v in rgb)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116  # noqa: E731
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def load_palette(path: Path) -> list[tuple[int, int, int]]:
    """Arquivo .hex (uma cor por linha, como no Lospec)."""
    cores = []
    for linha in path.read_text(encoding="utf-8").split():
        linha = linha.strip().lstrip("#")
        if len(linha) >= 6:
            cores.append((int(linha[0:2], 16), int(linha[2:4], 16), int(linha[4:6], 16)))
    return cores


def apply_palette(im: Image.Image, paleta: list[tuple[int, int, int]]) -> Image.Image:
    """Troca cada cor pela mais próxima da paleta em Lab (sem dithering). Alfa vira 0 ou 255."""
    if not paleta:
        return binarize_alpha(im)
    labs = [(c, srgb_to_lab(c)) for c in paleta]
    cache: dict[tuple[int, int, int], tuple[int, int, int]] = {}
    out = im.convert("RGBA").copy()
    p = out.load()
    for y in range(out.height):
        for x in range(out.width):
            r, g, b, a = p[x, y]
            if a < 128:
                p[x, y] = (0, 0, 0, 0)
                continue
            k = (r, g, b)
            if k not in cache:
                lab = srgb_to_lab(k)
                cache[k] = min(labs, key=lambda e: sum((u - v) ** 2 for u, v in zip(lab, e[1])))[0]
            p[x, y] = cache[k] + (255,)
    return out


def quantize_bits(im: Image.Image, bits: int) -> Image.Image:
    """Arredonda cada canal para `bits` bits (como o hardware: 3 = Mega Drive, 4 = PC-98, 5 = SNES/PS1)."""
    if bits <= 0 or bits >= 8:
        return im
    n = (1 << bits) - 1
    tabela = [round(round(v * n / 255) * 255 / n) for v in range(256)]
    out = im.convert("RGBA")
    r, g, b, a = out.split()
    return Image.merge("RGBA", (r.point(tabela), g.point(tabela), b.point(tabela), a))


def parse_palette(dados: bytes, nome: str) -> list[tuple[int, int, int]]:
    """Paleta anexada → lista de cores (sem repetir, na ordem do arquivo).
    Aceita .hex/.txt (uma cor hex por linha), .gpl (GIMP), .pal (JASC) e imagens (cores únicas, até 256)."""
    ext = Path(nome).suffix.lower()
    cores: list[tuple[int, int, int]] = []
    if ext in (".png", ".gif", ".bmp", ".webp", ".jpg", ".jpeg"):
        import io
        im = Image.open(io.BytesIO(dados)).convert("RGBA")
        vistas = {}
        for c in im.getdata() if not hasattr(im, "get_flattened_data") else im.get_flattened_data():
            if c[3] >= 128:
                vistas.setdefault(c[:3], None)
        cores = list(vistas)
        if len(cores) > 256:
            raise ValueError(f"the image has {len(cores)} colors; a palette holds at most 256")
        return cores
    texto = dados.decode("utf-8", errors="replace")
    linhas = [l.strip() for l in texto.splitlines() if l.strip()]
    if ext == ".gpl" or (linhas and linhas[0].startswith("GIMP Palette")):
        for l in linhas:
            partes = l.split()
            if len(partes) >= 3 and all(x.isdigit() for x in partes[:3]):
                cores.append(tuple(int(x) for x in partes[:3]))
    elif ext == ".pal" or (linhas and linhas[0].startswith("JASC-PAL")):
        for l in linhas[3:]:
            partes = l.split()
            if len(partes) >= 3 and all(x.isdigit() for x in partes[:3]):
                cores.append(tuple(int(x) for x in partes[:3]))
    else:
        import re
        for m in re.finditer(r"(?<![0-9a-fA-F])#?([0-9a-fA-F]{6})(?![0-9a-fA-F])", texto):
            h = m.group(1)
            cores.append((int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)))
    unicas = list(dict.fromkeys(cores))
    if not unicas:
        raise ValueError("no colors found in the file (use .hex, .gpl, .pal, .txt or an image)")
    if len(unicas) > 256:
        raise ValueError(f"the file has {len(unicas)} colors; a palette holds at most 256")
    return unicas


def binarize_alpha(im: Image.Image) -> Image.Image:
    out = im.convert("RGBA").copy()
    p = out.load()
    for y in range(out.height):
        for x in range(out.width):
            c = p[x, y]
            p[x, y] = c[:3] + (255,) if c[3] >= 128 else (0, 0, 0, 0)
    return out


def limit_colors(im: Image.Image, n: int) -> Image.Image:
    """Limita o número de cores (median cut, sem dithering), mantendo o alfa."""
    if n <= 0:
        return im
    alfa = im.getchannel("A")
    q = im.convert("RGB").quantize(colors=n, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGBA")
    q.putalpha(alfa)
    return q


# ---------------------------------------------------------------- grade


def find_grid(im: Image.Image, menor: int = 5, maior: int = 12) -> tuple[int, int, int]:
    """(tamanho do pixel falso, deslocamento x, deslocamento y): o tamanho com mais diferença nas bordas dos blocos."""
    g = im.convert("L")
    w, h = g.size
    px = g.load()
    col = [0] * (w - 1)
    for y in range(0, h, 3):
        for x in range(w - 1):
            col[x] += abs(px[x + 1, y] - px[x, y])
    lin = [0] * (h - 1)
    for x in range(0, w, 3):
        for y in range(h - 1):
            lin[y] += abs(px[x, y + 1] - px[x, y])
    media = sum(col) / len(col) + sum(lin) / len(lin)
    melhor = (0.0, 8, 0, 0)
    for s in range(menor, maior + 1):
        bx = max(range(s), key=lambda o: sum(col[x] for x in range(o + s - 1, w - 1, s)))
        by = max(range(s), key=lambda o: sum(lin[y] for y in range(o + s - 1, h - 1, s)))
        cx = range(bx + s - 1, w - 1, s)
        cy = range(by + s - 1, h - 1, s)
        borda = sum(col[x] for x in cx) / max(len(cx), 1) + sum(lin[y] for y in cy) / max(len(cy), 1)
        r = borda / max(media, 1e-6)
        if r > melhor[0] * 1.08:  # só troca por um tamanho maior se for claramente melhor
            melhor = (r, s, bx, by)
    return melhor[1], melhor[2], melhor[3]


def reduce_blocks(im: Image.Image, mascara: Image.Image | None, passo: float, ox: float = 0, oy: float = 0,
                  largura: int | None = None, altura: int | None = None, detalhe: float = 0.0) -> Image.Image:
    """Um pixel por bloco (cor mediana do miolo do bloco). `mascara` 'L' (255 = personagem) decide o alfa."""
    rgb = im.convert("RGB")
    src = rgb.load()
    m = mascara.load() if mascara is not None else None
    w = largura or int((im.width - ox) // passo)
    h = altura or int((im.height - oy) // passo)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    p = out.load()
    for y in range(h):
        for x in range(w):
            x0, x1 = int(ox + x * passo), int(ox + (x + 1) * passo)
            y0, y1 = int(oy + y * passo), int(oy + (y + 1) * passo)
            x1, y1 = min(x1, im.width), min(y1, im.height)
            if x1 <= x0 or y1 <= y0:
                continue
            ix = range(x0 + 1, x1 - 1) if x1 - x0 > 2 else range(x0, x1)
            iy = range(y0 + 1, y1 - 1) if y1 - y0 > 2 else range(y0, y1)
            if m is not None:
                # o bloco é do personagem se a maior parte do miolo for (a máscara fina guarda buracos e pontas)
                dentro = [(i, j) for i in ix for j in iy if m[i, j] >= 128]
                if len(dentro) * 2 < len(ix) * len(iy):
                    continue
                cores = sorted(src[i, j] for i, j in dentro)
            else:
                cores = sorted(src[i, j] for i in ix for j in iy)
            p[x, y] = cor_do_bloco(cores, detalhe) + (255,)
    return out


def cor_do_bloco(cores: list[tuple[int, int, int]], detalhe: float) -> tuple[int, int, int]:
    """Cor mediana do bloco. Com `detalhe` > 0, um detalhe que contrasta com o resto (olho, boca, fivela)
    vence a mediana se cobrir pelo menos essa fração do bloco: assim detalhes de 1 a 2 px não somem na redução."""
    mediana = cores[len(cores) // 2]
    if detalhe <= 0:
        return mediana
    diferentes = [c for c in cores if sum((a - b) ** 2 for a, b in zip(c, mediana)) > 60 ** 2]
    if len(diferentes) >= detalhe * len(cores):
        diferentes.sort(key=lambda c: sum(c))
        return diferentes[len(diferentes) // 2]
    return mediana


# ---------------------------------------------------------------- fundo


def color_background_mask(im: Image.Image, tolerancia: int = 40) -> Image.Image:
    """Recorte por cor (reserva para quando não há modelo de fundo): a cor da borda ligada à borda vira fundo.
    Devolve 'L' (255 = personagem)."""
    rgb = im.convert("RGB")
    pequeno = rgb.resize((max(rgb.width // 4, 1), max(rgb.height // 4, 1)), Image.NEAREST)
    w, h = pequeno.size
    p = pequeno.load()
    borda = sorted([p[x, y] for x in range(w) for y in (0, h - 1)] + [p[x, y] for y in range(h) for x in (0, w - 1)])
    fundo = borda[len(borda) // 2]
    parecido = lambda c: min(c) > 222 or sum(abs(c[i] - fundo[i]) for i in range(3)) < tolerancia  # noqa: E731
    m = Image.new("L", (w, h), 255)
    q = m.load()
    pilha = [(x, y) for x in range(w) for y in (0, h - 1)] + [(x, y) for y in range(h) for x in (0, w - 1)]
    while pilha:
        x, y = pilha.pop()
        if not (0 <= x < w and 0 <= y < h) or q[x, y] == 0 or not parecido(p[x, y]):
            continue
        q[x, y] = 0
        pilha += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return m.resize(im.size, Image.NEAREST)


def flat_background(im: Image.Image, limite: float = 12.0) -> tuple[int, int, int] | None:
    """Cor do fundo se a borda da imagem for lisa (o fundo pedido no prompt saiu certo); senão None."""
    a = np.asarray(im.convert("RGB"), dtype=np.int16)
    borda = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    cor = np.median(borda, axis=0)
    perto = np.abs(borda - cor).sum(axis=1) < 3 * limite
    if perto.mean() < 0.85:  # mais de 15% da borda foge da cor: fundo sujo (gradiente, cenário, sombra)
        return None
    return tuple(int(v) for v in np.median(borda[perto], axis=0))


def chroma_mask(im: Image.Image, modelo: Image.Image | None = None, tolerancia: int = 34,
                buraco_min: int = 48) -> Image.Image | None:
    """Recorte pela cor lisa do fundo, na resolução cheia. Devolve 'L' (255 = personagem) ou None se o fundo não é liso.
    - fundo ligado à borda sai sempre;
    - buracos fechados com a cor do fundo (entre braço e corpo, arrastão, fios de cabelo) saem se o fundo for colorido
      (chroma: verde/azul/magenta nunca aparecem no personagem) ou, com fundo branco/cinza, se o `modelo` (BiRefNet)
      também chamar aquele buraco de fundo — assim o branco dos olhos e da roupa fica;
    - com o `modelo`, o que está longe da silhueta dele (sombra solta, sujeira) também sai."""
    from scipy import ndimage

    cor = flat_background(im)
    if cor is None:
        return None
    a = np.asarray(im.convert("RGB"), dtype=np.int16)
    dist = np.abs(a - np.array(cor, dtype=np.int16)).sum(axis=2)
    fundo_cor = dist < tolerancia
    rotulos, n = ndimage.label(fundo_cor)
    if n == 0:
        return Image.new("L", im.size, 255)
    borda = np.unique(np.concatenate([rotulos[0], rotulos[-1], rotulos[:, 0], rotulos[:, -1]]))
    tamanhos = ndimage.sum_labels(np.ones_like(rotulos), rotulos, index=np.arange(n + 1))
    colorido = max(cor) - min(cor) > 60
    m_bi = None
    if modelo is not None:
        m_bi = np.asarray(modelo.convert("L").resize(im.size), dtype=np.float32) / 255
    sai = np.zeros(n + 1, bool)
    sai[borda] = True
    if colorido:
        sai |= tamanhos >= buraco_min
    elif m_bi is not None:
        media_bi = ndimage.mean(m_bi, rotulos, index=np.arange(n + 1))
        sai |= (tamanhos >= buraco_min) & (np.asarray(media_bi) < 0.5)
    sai[0] = False
    fundo = sai[rotulos]
    if m_bi is not None:  # longe da silhueta do modelo (≈ 2 blocos): sombra solta, sujeira
        perto = ndimage.binary_dilation(m_bi >= 0.5, iterations=16)
        fundo |= ~perto
    return Image.fromarray(np.where(fundo, 0, 255).astype(np.uint8), "L")


def combine_masks(a: Image.Image | None, b: Image.Image | None) -> Image.Image | None:
    """Personagem = onde as duas máscaras concordam (o que qualquer uma chama de fundo sai)."""
    if a is None:
        return b
    if b is None:
        return a
    a = a.convert("L").point(lambda v: 255 if v >= 128 else 0)
    b = b.convert("L").resize(a.size).point(lambda v: 255 if v >= 128 else 0)
    return Image.composite(a, Image.new("L", a.size, 0), b)


# ---------------------------------------------------------------- acabamento


def outline(im: Image.Image, so_em: Image.Image | None = None) -> Image.Image:
    """Contorno escuro colorido (tom escuro da própria cor, nunca preto puro) nos pixels da borda da silhueta.
    Só a borda externa; o interior não é tocado (mexer nele apaga olhos e bocas). `so_em` 'L' limita a área."""
    out = im.convert("RGBA").copy()
    p = out.load()
    lim = so_em.load() if so_em is not None else None
    w, h = out.size
    trocas = []
    for y in range(h):
        for x in range(w):
            c = p[x, y]
            if not c[3] or (lim is not None and lim[x, y] < 128):
                continue
            viz = ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
            if any(not (0 <= a < w and 0 <= b < h) or not p[a, b][3] for a, b in viz):
                if y == h - 1:  # corte na borda de baixo (busto) não é contorno
                    continue
                hh, ll, ss = colorsys.rgb_to_hls(*(v / 255 for v in c[:3]))
                if ll >= 0.22:
                    r, g, b = colorsys.hls_to_rgb(hh, min(ll * 0.38, 0.16), min(ss * 1.1, 1))
                    trocas.append((x, y, (round(r * 255), round(g * 255), round(b * 255), 255)))
    for x, y, c in trocas:
        p[x, y] = c
    return out


def crop_to_content(im: Image.Image, margem: int = 1) -> Image.Image:
    caixa = im.getbbox()
    if not caixa:
        return im
    return im.crop((max(caixa[0] - margem, 0), max(caixa[1] - margem, 0),
                    min(caixa[2] + margem, im.width), min(caixa[3] + margem, im.height)))


def fit_canvas(im: Image.Image, largura: int, altura: int, ancorar_embaixo: bool) -> Image.Image:
    """Põe o sprite numa tela fixa, centralizado (busto: encostado embaixo, ombros cortados pela borda)."""
    tela = Image.new("RGBA", (largura, altura), (0, 0, 0, 0))
    x = (largura - im.width) // 2
    y = altura - im.height if ancorar_embaixo else (altura - im.height) // 2
    if x >= 0 and y >= 0:
        tela.alpha_composite(im, (x, y))
    else:  # maior que a tela: corta o excesso
        tela.paste(im, (x, y), im)
    return tela


def upscale(im: Image.Image, fator: int) -> Image.Image:
    return im.resize((im.width * fator, im.height * fator), Image.NEAREST)


@dataclass
class StyleStats:
    cores: int
    borda_escura: float
    saturacao: float


def style_stats(im: Image.Image) -> StyleStats:
    """Medidas para comparar com o estilo aprovado: nº de cores, % da borda da silhueta escura, saturação média."""
    im = im.convert("RGBA")
    p = im.load()
    w, h = im.size
    cores = {p[x, y][:3] for x in range(w) for y in range(h) if p[x, y][3]}
    borda = escura = 0
    sats = []
    for y in range(h):
        for x in range(w):
            c = p[x, y]
            if not c[3]:
                continue
            _, ll, ss = colorsys.rgb_to_hls(*(v / 255 for v in c[:3]))
            sats.append(ss)
            viz = ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
            if y < h - 1 and any(not (0 <= a < w and 0 <= b < h) or not p[a, b][3] for a, b in viz):
                borda += 1
                escura += ll < 0.25
    return StyleStats(len(cores), 100 * escura / max(borda, 1), sum(sats) / max(len(sats), 1))


# ---------------------------------------------------------------- pixelização completa


@dataclass
class PixelSpec:
    grade: int = 0             # tamanho do pixel falso; 0 = detectar
    largura: int = 0           # tela final; 0 = só recortar no conteúdo
    altura: int = 0
    busto: bool = False        # encosta embaixo (ombros cortados pela borda)
    ocupar: float = 0.92       # busto: fração da altura da tela que o quadro gerado ocupa (sobra margem em cima)
    cores: int = 40            # limite de cores antes da paleta; 0 = sem limite
    contorno: bool = True
    paleta: list[tuple[int, int, int]] = field(default_factory=list)
    bits: int = 0              # profundidade por canal (sistemas como SNES); 0 = livre
    detalhe: float = 0.0       # 0 = mediana pura; 0,2–0,35 = detalhes pequenos que contrastam sobrevivem à redução


MARGEM_BUSTO = 0.06  # fração do quadrado que sobra acima da cabeça


def recorte_busto(im: Image.Image, fundo: Image.Image | None) -> tuple[Image.Image, Image.Image | None]:
    """Geração vertical (cintura para cima) → quadrado a partir do topo da cabeça. Assim o tamanho da cabeça e a
    margem de cima ficam iguais em todo busto, mesmo quando o modelo aproximaria a câmera (mãos perto do rosto)."""
    if im.height <= im.width:
        return im, fundo
    mascara = fundo if fundo is not None else color_background_mask(im)
    caixa = mascara.point(lambda v: 255 if v >= 128 else 0).getbbox()
    topo = caixa[1] if caixa else 0
    lado = im.width
    y0 = max(0, min(topo - round(MARGEM_BUSTO * lado), im.height - lado))
    corte = (0, y0, lado, y0 + lado)
    return im.crop(corte), (fundo.crop(corte) if fundo is not None else None)


def pixelize(im: Image.Image, fundo: Image.Image | None, spec: PixelSpec) -> Image.Image:
    """Imagem do modelo (pixels falsos) + máscara do personagem → sprite RGBA de pixel art de verdade."""
    if spec.busto:
        im, fundo = recorte_busto(im, fundo)
    if spec.busto and spec.altura:
        # busto: o quadro inteiro vira a tela final (o rosto domina o quadro)
        lado = max(round(min(spec.largura or spec.altura, spec.altura) * spec.ocupar), 8)
        passo = im.width / lado
        sprite = reduce_blocks(im, fundo, passo, largura=lado, altura=round(im.height / passo), detalhe=spec.detalhe)
    else:
        s, ox, oy = find_grid_offset(im, spec.grade) if spec.grade else find_grid(im)
        sprite = reduce_blocks(im, fundo, s, ox, oy, detalhe=spec.detalhe)
        sprite = crop_to_content(sprite)
    sprite = limit_colors(sprite, spec.cores)
    sprite = finish_colors(sprite, spec.paleta, spec.bits)
    if spec.largura and spec.altura and (sprite.width != spec.largura or sprite.height != spec.altura):
        sprite = fit_canvas(sprite, spec.largura, spec.altura, spec.busto)
    if spec.contorno:
        # o contorno cria tons escuros novos: limita de novo para respeitar o máximo de cores (ex.: 16 no SNES)
        sprite = finish_colors(limit_colors(outline(sprite), spec.cores), spec.paleta, spec.bits)
    return sprite


PALETA_PEQUENA = 8


def luma(c: tuple[int, int, int]) -> float:
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def apply_palette_by_tone(im: Image.Image, paleta: list[tuple[int, int, int]]) -> Image.Image:
    """Paletas pequenas (Game Boy, CGA...): a cor mais próxima jogaria quase tudo num tom só. Aqui o sprite é
    repartido pela claridade dos pixels: cada tom da paleta recebe uma faixa de claridade (escuro → escuro)."""
    n = len(paleta)
    out = binarize_alpha(im)
    p = out.load()
    alvo = sorted(paleta, key=luma)
    contagem: dict[int, int] = {}
    for y in range(out.height):
        for x in range(out.width):
            if p[x, y][3]:
                v = round(luma(p[x, y][:3]))
                contagem[v] = contagem.get(v, 0) + 1
    if not contagem:
        return out
    # nível de cada claridade: metade equalização (os tons da paleta são repartidos pela quantidade de pixels, como nos
    # sprites de Game Boy) e metade claridade linear (o que é claro continua claro)
    total = sum(contagem.values())
    lmin, lmax = min(contagem), max(contagem)
    nivel: dict[int, int] = {}
    acumulado = 0
    for v in sorted(contagem):
        f_eq = (acumulado + contagem[v] / 2) / total
        f_lin = (v - lmin) / max(lmax - lmin, 1)
        nivel[v] = min(n - 1, int((0.6 * f_eq + 0.4 * f_lin) * n))
        acumulado += contagem[v]
    for y in range(out.height):
        for x in range(out.width):
            if p[x, y][3]:
                p[x, y] = alvo[nivel[round(luma(p[x, y][:3]))]] + (255,)
    return out


def finish_colors(im: Image.Image, paleta: list[tuple[int, int, int]], bits: int) -> Image.Image:
    """Paleta fixa e/ou profundidade de cor do sistema; sempre deixa o alfa em 0 ou 255."""
    if paleta and len(paleta) <= PALETA_PEQUENA:
        return apply_palette_by_tone(quantize_bits(im, bits), paleta)
    return apply_palette(quantize_bits(im, bits), paleta)


def find_grid_offset(im: Image.Image, s: int) -> tuple[int, int, int]:
    """Com o tamanho do pixel conhecido, só acha o deslocamento da grade."""
    g = im.convert("L")
    w, h = g.size
    px = g.load()
    col = [sum(abs(px[x + 1, y] - px[x, y]) for y in range(0, h, 3)) for x in range(w - 1)]
    lin = [sum(abs(px[x, y + 1] - px[x, y]) for x in range(0, w, 3)) for y in range(h - 1)]
    bx = max(range(s), key=lambda o: sum(col[x] for x in range(o + s - 1, w - 1, s)))
    by = max(range(s), key=lambda o: sum(lin[y] for y in range(o + s - 1, h - 1, s)))
    return s, bx, by


# ---------------------------------------------------------------- inpaint sobre um sprite existente


@dataclass
class InpaintCanvas:
    tela: Image.Image          # RGB, tamanho do modelo (múltiplo de 8)
    mascara: Image.Image       # 'L', 255 = redesenhar (no tamanho da tela)
    origem: tuple[int, int]    # canto do sprite ampliado na tela
    fator: int                 # 1 pixel do sprite = fator px na tela


def inpaint_canvas(sprite: Image.Image, area: Image.Image, fator: int, largura: int, altura: int,
                   crescer: int = 1) -> InpaintCanvas:
    """Sprite RGBA + área a mudar ('L' no tamanho do sprite, 255 = mudar) → tela para o modelo.
    A área cresce `crescer` px para fora da silhueta (babados e saias podem aumentar um pouco).
    O sprite fica alinhado à grade do latente (8 px), então cada bloco volta a ser exatamente 1 pixel."""
    area = area.convert("L").point(lambda v: 255 if v >= 128 else 0)
    a = area.load()
    alfa = sprite.getchannel("A").load()
    w, h = sprite.size
    for _ in range(max(crescer, 0)):
        novos = [(x, y) for y in range(h) for x in range(w) if not a[x, y] and not alfa[x, y] and any(
            0 <= x + dx < w and 0 <= y + dy < h and a[x + dx, y + dy] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
        for x, y in novos:
            a[x, y] = 255
    grande = upscale(sprite.convert("RGBA"), fator)
    ox = max((largura - grande.width) // 2 // 8 * 8, 0)
    oy = max((altura - grande.height) // 2 // 8 * 8, 0)
    tela = Image.new("RGBA", (largura, altura), (255, 255, 255, 255))
    tela.alpha_composite(grande, (ox, oy))
    mascara = Image.new("L", (largura, altura), 0)
    mascara.paste(upscale(area, fator), (ox, oy))
    return InpaintCanvas(tela.convert("RGB"), mascara, (ox, oy), fator)


def inpaint_merge(sprite: Image.Image, area: Image.Image, gerado: Image.Image, fundo: Image.Image | None,
                  canvas: InpaintCanvas, paleta: list[tuple[int, int, int]], contorno: bool = True,
                  bits: int = 0, detalhe: float = 0.0) -> Image.Image:
    """Volta do modelo: dentro da área, um pixel por bloco do gerado (fundo → transparente); fora dela,
    o pixel original, intacto. Contorno só na parte nova."""
    area = area.convert("L").point(lambda v: 255 if v >= 128 else 0)
    # a área cresceu dentro de inpaint_canvas; recupera do próprio canvas
    area_usada = canvas.mascara.crop((canvas.origem[0], canvas.origem[1],
                                      canvas.origem[0] + sprite.width * canvas.fator,
                                      canvas.origem[1] + sprite.height * canvas.fator)).resize(sprite.size, Image.NEAREST)
    novo = reduce_blocks(gerado, fundo, canvas.fator, canvas.origem[0], canvas.origem[1], sprite.width, sprite.height,
                         detalhe=detalhe)
    novo = finish_colors(novo, paleta, bits)
    final = sprite.convert("RGBA").copy()
    final.paste(Image.new("RGBA", final.size, (0, 0, 0, 0)), mask=area_usada)
    final.alpha_composite(Image.composite(novo, Image.new("RGBA", novo.size, (0, 0, 0, 0)), area_usada))
    if contorno:
        final = outline(final, so_em=area_usada)
        final = finish_colors(final, paleta, bits)
        # garante que fora da área tudo continue original
        final.paste(sprite.convert("RGBA"), mask=area_usada.point(lambda v: 255 - v))
    return final
