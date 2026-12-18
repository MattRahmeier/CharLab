"""Draws the cover of each example workflow (example_workflows/<same name>.jpg, shown in ComfyUI's template gallery).

Usage: python tools/make_covers.py   (needs Pillow, which ComfyUI has)
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

RAIZ = Path(__file__).resolve().parent.parent / "example_workflows"
LADO, K = 768, 3  # final size and supersampling
FUNDO, PAINEL, CLARO, AMBAR, VERDE = "#1b1f23", "#262c31", "#eef0ee", "#f2b13c", "#4fc3a1"


class Tela:
    def __init__(self) -> None:
        self.im = Image.new("RGB", (LADO * K, LADO * K), FUNDO)
        self.d = ImageDraw.Draw(self.im)

    def linha(self, pontos, cor=CLARO, e=18):
        p = [(x * K, y * K) for x, y in pontos]
        self.d.line(p, fill=cor, width=e * K, joint="curve")
        for x, y in (p[0], p[-1]):  # round caps
            self.d.ellipse([x - e * K / 2, y - e * K / 2, x + e * K / 2, y + e * K / 2], fill=cor)

    def circulo(self, x, y, r, cor=CLARO, e=18, cheio=False):
        self.d.ellipse([(x - r) * K, (y - r) * K, (x + r) * K, (y + r) * K],
                       fill=cor if cheio else None, outline=cor, width=e * K)

    def caixa(self, x0, y0, x1, y1, cor=PAINEL, borda=None, e=10, raio=28):
        self.d.rounded_rectangle([x0 * K, y0 * K, x1 * K, y1 * K], raio * K, fill=cor, outline=borda, width=e * K)

    def poligono(self, pontos, cor):
        self.d.polygon([(x * K, y * K) for x, y in pontos], fill=cor)

    def boneco(self, x, y, s=1.0, cor=CLARO):
        """Stick figure with the head centered at (x, y)."""
        def p(dx, dy):
            return (x + dx * s, y + dy * s)
        e = max(6, round(18 * s))
        self.circulo(x, y, 58 * s, cor, e)
        self.linha([p(0, 58), p(0, 220)], cor, e)
        self.linha([p(-90, 160), p(0, 110), p(90, 160)], cor, e)
        self.linha([p(-70, 340), p(0, 220), p(70, 320)], cor, e)

    def lapis(self, x, y, s=1.0):
        """Pencil at 45 degrees with its tip at (x, y)."""
        def p(ao_longo, lado):
            return (x + (ao_longo + lado) * 0.707 * s, y + (lado - ao_longo) * 0.707 * s)
        self.poligono([p(0, 0), p(90, -48), p(90, 48)], CLARO)
        self.poligono([p(0, 0), p(32, -17), p(32, 17)], FUNDO)
        self.poligono([p(90, -48), p(300, -48), p(300, 48), p(90, 48)], AMBAR)
        self.linha([p(122, 0), p(280, 0)], FUNDO, max(4, round(8 * s)))
        self.poligono([p(314, -48), p(372, -48), p(372, 48), p(314, 48)], VERDE)

    def salvar(self, nome: str) -> None:
        destino = RAIZ / f"{nome}.jpg"
        self.im.resize((LADO, LADO), Image.LANCZOS).save(destino, quality=90)
        print("ok", destino.name)


def criar(t):
    t.boneco(290, 190, 1.15)
    t.lapis(380, 570, 0.95)


def um_no(t):
    t.caixa(110, 90, 660, 680, borda=VERDE)
    for y in (90, 680):
        t.circulo(384, y, 22, AMBAR, cheio=True)
    t.boneco(320, 210, 0.95)
    t.lapis(395, 525, 0.7)


def descricao(t):
    t.caixa(80, 100, 688, 330, borda=VERDE)
    t.poligono([(330, 325), (440, 325), (340, 400)], VERDE)
    for y, fim in ((165, 600), (215, 520), (265, 420)):
        t.linha([(140, y), (fim, y)], AMBAR if y == 265 else CLARO, 20)
    t.boneco(290, 440, 0.7)
    t.lapis(360, 655, 0.6)


def inpaint(t):
    camisa = [(280, 190), (180, 250), (130, 380), (215, 410), (250, 340), (250, 600),
              (520, 600), (520, 340), (555, 410), (640, 380), (590, 250), (490, 190), (385, 240)]
    t.poligono(camisa, PAINEL)
    t.linha(camisa + camisa[:1], CLARO, 16)
    for x in range(285, 480, 60):  # dashed selection
        for y in (330, 520):
            t.linha([(x, y), (x + 30, y)], VERDE, 10)
    for y in range(350, 500, 60):
        for x in (285, 495):
            t.linha([(x, y), (x, y + 30)], VERDE, 10)
    t.lapis(370, 440, 0.8)


def pixels(t):
    for i in range(10):
        for j in range(10):
            if (i + j) % 2:
                t.caixa(104 + i * 56, 104 + j * 56, 160 + i * 56, 160 + j * 56, raio=0)
    mapa = ["..####..", "..#..#..", "..####..", "...##...", "########", "#..##..#", "...##...", "..####..", "..#..#..", ".##..##."]
    for j, linha in enumerate(mapa):
        for i, c in enumerate(linha):
            if c == "#":
                t.caixa(160 + i * 56, 104 + j * 56, 216 + i * 56, 160 + j * 56, AMBAR if j < 4 else CLARO, raio=0)


def referencia(t):
    t.caixa(70, 190, 340, 560, borda=CLARO)
    t.circulo(260, 280, 34, AMBAR, cheio=True)
    t.poligono([(90, 540), (180, 380), (250, 480), (280, 440), (320, 540)], VERDE)
    t.linha([(370, 375), (440, 375)], AMBAR, 20)
    t.linha([(415, 345), (445, 375), (415, 405)], AMBAR, 20)
    t.boneco(575, 250, 0.9)


def treinar(t):
    for x, s, cor in ((170, 0.6, "#6b747b"), (330, 0.78, "#a9b0b3"), (540, 1.0, CLARO)):
        t.boneco(x, 500 - 340 * s, s, cor)
    t.linha([(130, 620), (630, 620)], AMBAR, 22)
    t.linha([(585, 575), (635, 620), (585, 665)], AMBAR, 22)
    t.linha([(130, 130), (130, 210)], VERDE, 14)
    t.linha([(90, 170), (170, 170)], VERDE, 14)


def biblioteca(t):
    for i, x in enumerate((80, 414)):
        for j, y in enumerate((80, 414)):
            t.caixa(x, y, x + 274, y + 274, borda=AMBAR if (i, j) == (1, 1) else None)
            if (i, j) != (1, 1):
                t.boneco(x + 137, y + 62, 0.48)
    t.linha([(551, 490), (551, 612)], AMBAR, 24)
    t.linha([(490, 551), (612, 551)], AMBAR, 24)


CAPAS = {"1": criar, "1b": um_no, "2": inpaint, "3": pixels, "4": referencia, "5": treinar, "6": biblioteca, "7": descricao}


def main() -> None:
    for wf in sorted(RAIZ.glob("CharLab *.json")):
        tela = Tela()
        CAPAS[wf.name.split(" ")[1]](tela)
        tela.salvar(wf.stem)


if __name__ == "__main__":
    main()
