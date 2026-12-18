"""Testes do núcleo do CharLab (sem ComfyUI): python tests/test_core.py"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from charlab import core  # noqa: E402

PALETA = Path(__file__).resolve().parent.parent / "palettes" / "icarusavery-256.hex"


def falso(sprite: Image.Image, s: int = 8, ox: int = 3, oy: int = 5) -> Image.Image:
    """Sprite → imagem 'de modelo': blocos de s px com ruído leve, deslocados, sobre branco."""
    w, h = sprite.width * s + 16, sprite.height * s + 16
    im = Image.new("RGB", (w, h), (255, 255, 255))
    grande = sprite.resize((sprite.width * s, sprite.height * s), Image.NEAREST)
    im.paste(grande, (ox, oy), grande)
    p = im.load()
    for y in range(0, h, 7):
        for x in range(0, w, 5):
            r, g, b = p[x, y]
            p[x, y] = (max(r - 6, 0), g, min(b + 6, 255))
    return im


def boneco() -> Image.Image:
    sp = Image.new("RGBA", (12, 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(sp)
    d.ellipse((3, 0, 8, 5), fill=(230, 180, 150, 255))
    d.rectangle((2, 6, 9, 14), fill=(200, 30, 40, 255))
    d.rectangle((3, 15, 4, 19), fill=(40, 40, 60, 255))
    d.rectangle((7, 15, 8, 19), fill=(40, 40, 60, 255))
    return sp


def test_grade() -> None:
    s, ox, oy = core.find_grid(falso(boneco()))
    assert s == 8 and ox == 3 and oy == 5, (s, ox, oy)


def test_pixelize_volta_ao_sprite() -> None:
    im = falso(boneco())
    m = core.color_background_mask(im)
    sp = core.pixelize(im, m, core.PixelSpec(cores=0, contorno=False))
    # conteúdo do boneco: x 2..9, y 0..19 → 8×20, mais 1 px de margem (em cima não há espaço)
    assert sp.size == (10, 21), sp.size
    assert sp.getpixel((5 - 1, 10))[:3] == (200, 30, 40)


def test_paleta_e_contorno() -> None:
    pal = core.load_palette(PALETA)
    assert len(pal) == 256
    sp = core.pixelize(falso(boneco()), None, core.PixelSpec(paleta=pal))
    cores = {sp.getpixel((x, y))[:3] for x in range(sp.width) for y in range(sp.height) if sp.getpixel((x, y))[3]}
    assert cores <= set(pal)


def test_busto_tela_fixa() -> None:
    im = falso(boneco()).resize((512, 512))
    sp = core.pixelize(im, core.color_background_mask(im), core.PixelSpec(largura=96, altura=96, busto=True))
    assert sp.size == (96, 96)


def test_busto_recorta_a_partir_da_cabeca() -> None:
    im = Image.new("RGB", (400, 600), (255, 255, 255))
    ImageDraw.Draw(im).ellipse((150, 120, 250, 220), fill=(200, 60, 60))  # cabeça começa em y=120
    ImageDraw.Draw(im).rectangle((100, 220, 300, 599), fill=(40, 40, 120))
    corte, _ = core.recorte_busto(im, None)
    assert corte.size == (400, 400)
    caixa = core.color_background_mask(corte).getbbox()
    assert 0 < caixa[1] <= round(core.MARGEM_BUSTO * 400) + 8, caixa  # margem pequena acima da cabeça


def test_recorte_por_cor_guarda_buracos_e_branco_interno() -> None:
    im = Image.new("RGB", (200, 300), (0, 200, 0))  # fundo verde liso
    d = ImageDraw.Draw(im)
    d.rectangle((60, 40, 140, 260), fill=(200, 40, 50))  # corpo
    d.rectangle((90, 100, 110, 140), fill=(0, 200, 0))   # buraco fechado (entre braço e corpo)
    m = core.chroma_mask(im)
    assert m is not None and m.getpixel((100, 120)) == 0 and m.getpixel((70, 50)) == 255 and m.getpixel((5, 5)) == 0
    # fundo branco: o branco fechado (olho, camisa) fica, a menos que o modelo de fundo também o chame de fundo
    im = Image.new("RGB", (200, 300), (255, 255, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((60, 40, 140, 260), fill=(200, 40, 50))
    d.rectangle((90, 100, 110, 140), fill=(255, 255, 255))
    assert core.chroma_mask(im).getpixel((100, 120)) == 255
    modelo = Image.new("L", im.size, 0)
    ImageDraw.Draw(modelo).rectangle((60, 40, 140, 260), fill=255)
    ImageDraw.Draw(modelo).rectangle((90, 100, 110, 140), fill=0)
    assert core.chroma_mask(im, modelo).getpixel((100, 120)) == 0
    # fundo sujo (gradiente): sem recorte por cor
    grad = Image.linear_gradient("L").resize((200, 300)).convert("RGB")
    assert core.chroma_mask(grad) is None


def test_inpaint_preserva_fora_da_area() -> None:
    sp = boneco()
    area = Image.new("L", sp.size, 0)
    ImageDraw.Draw(area).rectangle((2, 6, 9, 14), fill=255)  # só a camisa
    cv = core.inpaint_canvas(sp, area, 8, 256, 256, crescer=1)
    assert cv.origem[0] % 8 == 0 and cv.origem[1] % 8 == 0
    gerado = cv.tela.copy()
    ImageDraw.Draw(gerado).rectangle((cv.origem[0] + 2 * 8, cv.origem[1] + 6 * 8,
                                      cv.origem[0] + 10 * 8 - 1, cv.origem[1] + 15 * 8 - 1), fill=(20, 120, 40))
    final = core.inpaint_merge(sp, area, gerado, core.color_background_mask(gerado), cv, [], contorno=False)
    assert final.getpixel((5, 10))[:3] == (20, 120, 40)  # camisa nova
    for xy in [(5, 2), (3, 17), (8, 18)]:  # rosto e pernas intactos
        assert final.getpixel(xy) == sp.getpixel(xy), xy


def test_bits_do_sistema() -> None:
    im = Image.new("RGBA", (2, 1), (0, 0, 0, 0))
    im.putpixel((0, 0), (200, 100, 37, 255))
    q = core.quantize_bits(im, 3)  # Mega Drive: 8 níveis por canal (0, 36, 73, ..., 255)
    r, g, b, a = q.getpixel((0, 0))
    niveis = {round(i * 255 / 7) for i in range(8)}
    assert {r, g, b} <= niveis and a == 255, (r, g, b)
    assert q.getpixel((1, 0))[3] == 0


def test_limite_de_cores_com_contorno() -> None:
    sp = core.pixelize(falso(boneco()), None, core.PixelSpec(cores=3, contorno=True, bits=5))
    cores = {sp.getpixel((x, y))[:3] for x in range(sp.width) for y in range(sp.height) if sp.getpixel((x, y))[3]}
    assert len(cores) <= 3, len(cores)


def test_paleta_pequena_usa_todos_os_tons() -> None:
    gb = core.load_palette(PALETA.parent / "game-boy-pocket.hex")
    im = Image.new("RGBA", (4, 1))
    for x, v in enumerate((20, 40, 60, 80)):  # quatro tons escuros: pela cor mais próxima virariam um só
        im.putpixel((x, 0), (v, v, v, 255))
    out = core.finish_colors(im, gb, 0)
    assert len({out.getpixel((x, 0))[:3] for x in range(4)}) == 4


def test_ler_paletas_anexadas() -> None:
    gpl = b"GIMP Palette\nName: x\n#\n  0   0   0 preto\n255 255 255 branco\n"
    assert core.parse_palette(gpl, "x.gpl") == [(0, 0, 0), (255, 255, 255)]
    jasc = b"JASC-PAL\r\n0100\r\n2\r\n255 0 0\r\n0 0 255\r\n"
    assert core.parse_palette(jasc, "x.pal") == [(255, 0, 0), (0, 0, 255)]
    assert core.parse_palette(b"#ff0000\n00ff00 ; verde\n", "x.hex") == [(255, 0, 0), (0, 255, 0)]
    import io
    buf = io.BytesIO()
    img = Image.new("RGB", (2, 1), (1, 2, 3))
    img.putpixel((1, 0), (4, 5, 6))
    img.save(buf, "PNG")
    assert core.parse_palette(buf.getvalue(), "x.png") == [(1, 2, 3), (4, 5, 6)]
    try:
        core.parse_palette(b"nada aqui", "x.txt")
        raise AssertionError("aceitou arquivo sem cores")
    except ValueError:
        pass


def test_trava_de_seguranca() -> None:
    from charlab import seguranca
    for texto in ("1girl, loli", "child, smile", "a 15 year old girl", "teenage boy", "aged down", "menina", "Shota"):
        try:
            seguranca.conferir({"aparencia": texto}, 4)
            raise AssertionError(f"deixou passar: {texto}")
        except ValueError:
            pass
    seguranca.conferir({"aparencia": "1girl, solo, adult woman, black hair", "roupa": "school uniform"}, 4)
    try:
        seguranca.conferir({"roupa": "school uniform"}, 1)
        raise AssertionError("uniforme escolar com pouca roupa passou")
    except ValueError:
        pass
    pos, neg = seguranca.blindar("1girl, solo", "lowres")
    assert pos.startswith("adult, ") and "loli" in neg and "child" in neg


if __name__ == "__main__":
    falhas = 0
    for nome, f in list(globals().items()):
        if nome.startswith("test_"):
            try:
                f()
                print("ok  ", nome)
            except AssertionError as e:
                falhas += 1
                print("FALHOU", nome, e)
    sys.exit(1 if falhas else 0)
