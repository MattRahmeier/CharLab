"""CharLab pela linha de comando (para agentes de AI e scripts). Fala com o ComfyUI local pela API, usando os
mesmos nós dos workflows prontos. Só a biblioteca padrão do Python (+ Pillow para `inpaint`).

Exemplos:
    python cli/charlab_cli.py status
    python cli/charlab_cli.py criar --nome bruxa --aparencia "1girl, solo, green eyes, long red hair" \\
        --roupa "witch hat, black robe" --variacoes 3 --saida ./bruxa
    python cli/charlab_cli.py busto --nome rei --aparencia "1boy, solo, old man, white beard" --roupa "gold crown"
    python cli/charlab_cli.py fundo --imagem foto.png --saida ./recorte
    python cli/charlab_cli.py inpaint --sprite bruxa_001.png --area area.png --novo "red dress" --evitar "black robe"
    python cli/charlab_cli.py referencia --referencia ref.png --modo_referencia img2img --forca_referencia 0.6 --nome x
    python cli/charlab_cli.py paleta --arquivo minha.gpl [--nome minha-paleta]
    python cli/charlab_cli.py biblioteca --nome "Bruxa" --aparencia "..." --variacoes 4   (gera e guarda para treino)
    python cli/charlab_cli.py treinar --nome "Bruxa" [--passos 500]                        (treina a LoRA do personagem)
    python cli/charlab_cli.py criar --personagem_biblioteca "Bruxa" --expressao sorrindo --enquadramento "selfie (de cima)"

Opções comuns: --url (padrão http://127.0.0.1:8188), --seed, --variacoes, --paleta (arquivo .hex ou nome de sistema,
ex.: "SNES (15 bits)"), --estilo, --enquadramento (corpo inteiro, busto, selfie (de frente), selfie no espelho,
foto candid (distraída)...), --nivel_roupa (4 completa ... 2 banho; só adultos, a trava de segurança é sempre ligada),
--roupa_intima (peças nos níveis 1 e 2), --pose_corpo e --objeto (pose do corpo inteiro; objeto nas poses com objeto), --resolucao (normal | alta | fina), --fundo (automático, branco, cinza...),
--largura/--altura, --negativo, --saida (pasta para copiar os PNGs; sem ela, ficam em ComfyUI/output/CharLab).
`inpaint`: --area é um PNG do tamanho do sprite com a área a mudar em branco (o resto preto/transparente).
Saída: lista dos PNGs gerados (um por linha: o sprite e a cópia ampliada _xN); com --json, um JSON.
"""
from __future__ import annotations

import argparse
import copy
import io
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

API = Path(__file__).resolve().parent / "api"


class Comfy:
    def __init__(self, url: str) -> None:
        self.url = url.rstrip("/")

    def get(self, caminho: str) -> bytes:
        try:
            with urllib.request.urlopen(self.url + caminho, timeout=120) as r:
                return r.read()
        except urllib.error.URLError as e:
            if caminho == "/system_stats":
                raise
            raise SystemExit(f"Perdi a conexão com o ComfyUI ({e.reason}). Ele fechou ou reiniciou? Abra e rode de novo.")

    def post(self, caminho: str, corpo: dict) -> dict:
        req = urllib.request.Request(self.url + caminho, data=json.dumps(corpo).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise SystemExit(f"ComfyUI recusou o workflow: {e.read().decode(errors='replace')}")

    def enviar(self, arquivo: Path, nome: str) -> str:
        fronteira = uuid.uuid4().hex
        corpo = (f"--{fronteira}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{nome}\"\r\n"
                 f"Content-Type: image/png\r\n\r\n").encode() + arquivo.read_bytes() + \
            f"\r\n--{fronteira}\r\nContent-Disposition: form-data; name=\"overwrite\"\r\n\r\ntrue\r\n--{fronteira}--\r\n".encode()
        req = urllib.request.Request(self.url + "/upload/image", data=corpo,
                                     headers={"Content-Type": f"multipart/form-data; boundary={fronteira}"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read())["name"]

    def rodar(self, wf: dict) -> dict:
        pid = self.post("/prompt", {"prompt": wf, "client_id": "charlab-cli"})["prompt_id"]
        while True:
            h = json.loads(self.get(f"/history/{pid}"))
            if pid in h:
                st = h[pid].get("status", {})
                if st.get("status_str") == "error":
                    tipos = {m[0]: m[1] for m in st.get("messages", [])}
                    if "execution_error" in tipos:
                        erro = tipos["execution_error"].get("exception_message", "").strip()
                        raise SystemExit(f"Erro no ComfyUI: {erro}")
                    if "execution_interrupted" in tipos:
                        raise SystemExit("Interrompido no ComfyUI (alguém clicou em cancelar ou a fila foi limpa). "
                                         "Rode de novo.")
                    raise SystemExit(f"Erro no ComfyUI: {st}")
                if st.get("completed"):
                    return h[pid]["outputs"]
            time.sleep(1)


def carregar_api(nome: str) -> dict:
    return copy.deepcopy(json.loads((API / f"{nome}.json").read_text(encoding="utf-8")))


def no(wf: dict, classe: str) -> dict:
    return next(v for v in wf.values() if v["class_type"] == classe)["inputs"]


def aplicar_personagem(wf: dict, a: argparse.Namespace) -> None:
    p = no(wf, "CharLabPersonagem")
    # a garçonete do exemplo não vaza (bandeja); no inpaint nunca, senão ela entra no prompt da área
    if getattr(a, "personagem_biblioteca", None) or getattr(a, "aparencia", None) or getattr(a, "comando", None) == "inpaint":
        p.update(aparencia="", roupa="", pose="", negativo="")
    if getattr(a, "ficha", None):  # prompt salvo: a ficha inteira, e a seed dele se --seed não veio
        dados = json.loads(Path(a.ficha).read_text(encoding="utf-8"))
        p.update({k: v for k, v in dados.get("ficha", {}).items() if k in p})
        if a.seed is None and dados.get("seed") is not None:
            a.seed = dados["seed"]
        if a.variacoes is None and dados.get("variacoes"):  # o lote muda o ruído: mesma seed + mesmo lote = mesma imagem
            a.variacoes = dados["variacoes"]
    corpo = {f"corpo_{x}": getattr(a, f"corpo_{x}", None) for x in ("pernas", "coxas", "bunda", "seios", "gordura", "musculos")}
    if any(v is not None for v in corpo.values()):
        p["corpo"] = True
        p.update({k: v for k, v in corpo.items() if v is not None})
    if getattr(a, "outros", None):
        a.outros = "\n".join(x.strip() for x in a.outros.replace(" | ", "\n").splitlines() if x.strip())
    if getattr(a, "personagem_biblioteca", None):
        p["biblioteca"] = a.personagem_biblioteca
    if getattr(a, "gesto_maos", None):
        p["gesto_maos"] = a.gesto_maos
    if any(getattr(a, c, None) for c in ("largura", "altura", "grade", "cores_max", "ocupar")):
        p["avancado"] = True
    for campo in ("nome", "aparencia", "roupa", "nivel_roupa", "pose", "negativo", "enquadramento", "estilo", "paleta",
                  "expressao", "foco", "foco_outro", "roupa_intima", "intima_tipo", "expor", "resolucao", "fundo", "pose_corpo", "objeto", "angulo", "grupo", "outros", "acao", "parceiro", "papel",
                  "tipo", "cenario", "companheiro_1", "companheiro_2",
                  "largura", "altura", "ocupar", "grade", "cores_max", "modelo", "lora", "forca_lora", "lora_extra",
                  "forca_lora_extra", "detalhes"):
        v = getattr(a, campo, None)
        if v is not None:
            p[campo] = v
    if getattr(a, "sem_contorno", False):
        p["contorno"] = False
    if getattr(a, "descricao", None):  # o Qwen local preenche aparência/roupa/expressão: entra o nó Descrever
        pid = next(k for k, v in wf.items() if v["class_type"] == "CharLabPersonagem")
        for v in wf.values():
            for k, x in v["inputs"].items():
                if x == [pid, 0]:
                    v["inputs"][k] = ["990", 0]
        wf["990"] = {"class_type": "CharLabDescrever",
                     "inputs": {"personagem": [pid, 0], "descricao": a.descricao, "seed": a.seed or 0}}


def baixar(c: Comfy, saidas: dict, destino: Path | None) -> list[str]:
    arquivos = []
    for out in saidas.values():
        for img in out.get("images", []):
            sub, nome = img["subfolder"], img["filename"]
            original = nome.replace(f"_x{nome.rsplit('_x', 1)[-1]}", ".png") if "_x" in nome else nome
            for n in {nome, original}:
                q = urllib.parse.urlencode({"filename": n, "subfolder": sub, "type": img["type"]})
                if destino:
                    destino.mkdir(parents=True, exist_ok=True)
                    (destino / n).write_bytes(c.get(f"/view?{q}"))
                    arquivos.append(str(destino / n))
                else:
                    arquivos.append(f"output/{sub}/{n}")
    return sorted(set(arquivos))


def main() -> None:
    ap = argparse.ArgumentParser(description="CharLab: sprites em pixel art pelo ComfyUI local.")
    ap.add_argument("comando", choices=["status", "criar", "busto", "fundo", "inpaint", "referencia", "paleta",
                                        "biblioteca", "treinar"])
    ap.add_argument("--url", default="http://127.0.0.1:8188")
    ap.add_argument("--saida", type=Path)
    ap.add_argument("--json", action="store_true")
    for campo in ("nome", "aparencia", "roupa", "pose", "negativo", "enquadramento", "estilo", "paleta", "modelo", "lora",
                  "lora_extra", "expressao", "foco", "foco_outro", "gesto_maos", "personagem_biblioteca", "roupa_intima", "objeto",
                  "intima_tipo", "expor"):
        ap.add_argument(f"--{campo}")
    ap.add_argument("--tipo", help="sprite (pixel art) | anime | realista (foto)")
    ap.add_argument("--cenario", help="cenário: quarto, banheiro, metrô (vagão), sala de aula, escritório (empresa)... (lista no status)")
    ap.add_argument("--companheiro_1", help="personagem já criado, pelo nome (biblioteca ou ficha salva)")
    ap.add_argument("--companheiro_2", help="mais um personagem já criado, pelo nome")
    ap.add_argument("--descricao", help="descrição em português; o Qwen local preenche aparência, roupa e expressão "
                    "(nó Descrever). Um agente também pode preencher --aparencia/--roupa direto.")
    ap.add_argument("--pose_corpo", help="pose do corpo: agachada (joelhos dobrados), de cócoras, ajoelhada, deitada de costas, "
                    "pegando algo no chão (foco na bunda), tomando banho (chuveiro), manipulando objeto... (lista no status)")
    ap.add_argument("--angulo", help="ângulo da câmera: de frente, três quartos, de perfil, de costas, de cima (plongée)... (lista no status)")
    ap.add_argument("--grupo", help="1 personagem (solo) | 2 personagens | 3 personagens")
    ap.add_argument("--outros", help="com --grupo 2 ou 3: os outros personagens, um por linha (ou separados por ' | ')")
    ap.add_argument("--ficha", type=Path, help="reaproveitar um prompt salvo: output/CharLab/prompts/<nome>/<arquivo>.json")
    for parte in ("pernas", "coxas", "bunda", "seios", "gordura", "musculos"):
        ap.add_argument(f"--corpo_{parte}", type=float,
                        help="controle de corpo, -1 a 1")
    ap.add_argument("--acao", help="ação (lista no status)")
    ap.add_argument("--parceiro", help="nas ações a dois: o outro personagem, em tags")
    ap.add_argument("--papel", help="ativo (por cima) | passivo (por baixo)")
    ap.add_argument("--resolucao", help="normal, alta ou fina (mais pixels = mais detalhe)")
    ap.add_argument("--fundo", help="automático (pela roupa), branco, cinza (roupa ou cabelo brancos), verde chroma, azul chroma ou magenta")
    for campo in ("largura", "altura", "grade", "cores_max", "nivel_roupa"):
        ap.add_argument(f"--{campo}", type=int)
    ap.add_argument("--ocupar", type=float)
    ap.add_argument("--forca_lora", type=float)
    ap.add_argument("--forca_lora_extra", type=float)
    ap.add_argument("--detalhes", type=float, help="0 a 0.5: preservar detalhes pequenos na redução")
    ap.add_argument("--sem-contorno", dest="sem_contorno", action="store_true")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--variacoes", type=int)
    ap.add_argument("--imagem", type=Path, help="fundo: imagem de entrada")
    ap.add_argument("--sprite", type=Path, help="inpaint: sprite PNG")
    ap.add_argument("--area", type=Path, help="inpaint: PNG com a área a mudar em branco")
    ap.add_argument("--novo", help="inpaint: o que desenhar na área")
    ap.add_argument("--evitar", default="", help="inpaint: o que não deve aparecer")
    ap.add_argument("--forca", type=float, help="inpaint: 0.75 a 1.0 (padrão 0.9)")
    ap.add_argument("--crescer", type=int)
    ap.add_argument("--referencia", type=Path, help="referencia: imagem de referência")
    ap.add_argument("--modo_referencia", choices=["img2img", "ip-adapter"], default="img2img")
    ap.add_argument("--forca_referencia", type=float, default=0.6)
    ap.add_argument("--arquivo", type=Path, help="paleta: arquivo .hex, .gpl, .pal, .txt ou imagem")
    ap.add_argument("--lado", type=int, help="treinar: tamanho das imagens de treino (768 é bem mais rápido)")
    ap.add_argument("--passos", type=int, default=400, help="treinar: passos (400 em 768 px ~ 1 h numa RTX 3060)")
    a = ap.parse_args()
    c = Comfy(a.url)
    try:
        c.get("/system_stats")
    except (urllib.error.URLError, OSError):
        raise SystemExit(f"ComfyUI fechado em {a.url}. Abra o ComfyUI e tente de novo.")

    if a.comando == "status":
        print(json.dumps(json.loads(c.get("/charlab/status")), ensure_ascii=False, indent=1))
        return
    if a.comando == "paleta":
        if not a.arquivo:
            raise SystemExit("paleta: falta --arquivo")
        fronteira = uuid.uuid4().hex
        partes = [f"--{fronteira}\r\nContent-Disposition: form-data; name=\"arquivo\"; filename=\"{a.arquivo.name}\"\r\n"
                  f"Content-Type: application/octet-stream\r\n\r\n".encode() + a.arquivo.read_bytes() + b"\r\n"]
        if a.nome:
            partes.append(f"--{fronteira}\r\nContent-Disposition: form-data; name=\"nome\"\r\n\r\n{a.nome}\r\n".encode())
        corpo = b"".join(partes) + f"--{fronteira}--\r\n".encode()
        req = urllib.request.Request(c.url + "/charlab/paleta", data=corpo,
                                     headers={"Content-Type": f"multipart/form-data; boundary={fronteira}"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                print(json.dumps(json.loads(r.read()), ensure_ascii=False))
        except urllib.error.HTTPError as e:
            raise SystemExit(f"paleta recusada: {e.read().decode(errors='replace')}")
        return
    if a.comando == "treinar":
        if not a.nome:
            raise SystemExit("treinar: falta --nome (o personagem da biblioteca)")
        wf = carregar_api("treinar")
        no(wf, "CharLabDadosTreino")["personagem"] = a.nome
        if a.lado:
            no(wf, "CharLabDadosTreino")["lado"] = a.lado
        t = no(wf, "TrainLoraNode")
        t["steps"] = a.passos
        print(f"Treinando a LoRA de '{a.nome}' ({a.passos} passos). Isso demora; não feche o ComfyUI.", flush=True)
        c.rodar(wf)
        print("LoRA treinada. Use --personagem_biblioteca \"" + a.nome + "\" para gerar com ela.")
        return
    if a.comando == "biblioteca":
        wf = carregar_api("biblioteca")
        aplicar_personagem(wf, a)
        g = no(wf, "CharLabGerar")
        g["seed"] = a.seed if a.seed is not None else int(time.time()) % 1_000_000
        if a.variacoes:
            g["variacoes"] = a.variacoes
        c.rodar(wf)
        print(json.dumps(json.loads(c.get("/charlab/biblioteca")), ensure_ascii=False, indent=1))
        return
    if a.comando in ("criar", "busto", "referencia"):
        wf = carregar_api(a.comando)
        if a.comando == "referencia":
            if not a.referencia:
                raise SystemExit("referencia: falta --referencia")
            no(wf, "LoadImage")["image"] = c.enviar(a.referencia, f"charlab_cli_ref_{a.referencia.name}")
            r = no(wf, "CharLabReferencia")
            r["modo"], r["forca"] = a.modo_referencia, a.forca_referencia
        aplicar_personagem(wf, a)
        g = no(wf, "CharLabGerar")
        g["seed"] = a.seed if a.seed is not None else int(time.time()) % 1_000_000
        if a.variacoes:
            g["variacoes"] = a.variacoes
    elif a.comando == "fundo":
        if not a.imagem:
            raise SystemExit("fundo: falta --imagem")
        wf = carregar_api("fundo")
        aplicar_personagem(wf, a)
        no(wf, "LoadImage")["image"] = c.enviar(a.imagem, f"charlab_cli_{a.imagem.name}")
    else:
        if not (a.sprite and a.area and a.novo):
            raise SystemExit("inpaint: precisa de --sprite, --area e --novo")
        wf = carregar_api("inpaint")
        aplicar_personagem(wf, a)
        carga = no(wf, "CharLabCarregarSprite")
        carga["image"] = c.enviar(a.sprite, f"charlab_cli_{a.sprite.name}")
        carga["area_arquivo"] = c.enviar(a.area, f"charlab_cli_area_{a.area.name}")
        ip = no(wf, "CharLabInpaint")
        ip["novo"], ip["evitar"] = a.novo, a.evitar
        ip["seed"] = a.seed if a.seed is not None else int(time.time()) % 1_000_000
        for campo in ("forca", "crescer", "variacoes"):
            if getattr(a, campo) is not None:
                ip[campo] = getattr(a, campo)
    saidas = c.rodar(wf)
    arquivos = baixar(c, saidas, a.saida)
    if a.json:
        print(json.dumps({"arquivos": arquivos}, ensure_ascii=False, indent=1))
    else:
        print("\n".join(arquivos))


if __name__ == "__main__":
    main()
