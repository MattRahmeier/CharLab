"""CharLab: criação de sprites em pixel art dentro do ComfyUI.

Pacote de nós customizados: ponha esta pasta (ou um atalho para ela) em ComfyUI/custom_nodes e reinicie.
Os workflows prontos aparecem em Workflow → Procurar modelos → CharLab; as instruções ficam na aba CharLab (i).
"""
from __future__ import annotations

import json

from .charlab.nodes import NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS, PRESETS, lista, paletas
from .charlab.models import status

WEB_DIRECTORY = "./web"


def _copiar_exemplo() -> None:
    """Põe o sprite de exemplo em input/ (os workflows prontos abrem com ele)."""
    import shutil
    from pathlib import Path

    import folder_paths
    origem = Path(__file__).resolve().parent / "exemplo" / "charlab_exemplo.png"
    destino = Path(folder_paths.get_input_directory()) / origem.name
    if origem.exists() and not destino.exists():
        shutil.copyfile(origem, destino)


try:
    _copiar_exemplo()
except Exception as e:
    print(f"[CharLab] não copiei o sprite de exemplo: {e}")

try:
    from aiohttp import web
    from server import PromptServer

    @PromptServer.instance.routes.get("/charlab/status")
    async def charlab_status(_request):
        return web.json_response({
            "modelos": status(lista),
            "estilos": list(PRESETS["estilos"]),
            "enquadramentos": list(PRESETS["enquadramentos"]),
            "paletas": paletas(),
            "niveis_roupa": [n["nome"] for n in PRESETS["niveis_roupa"]],
            "poses_corpo": list(PRESETS.get("poses_corpo", {})),
            "resolucoes": list(PRESETS.get("resolucoes", {})),
            "fundos": list(PRESETS.get("fundos", {})),
            "angulos": list(PRESETS.get("angulos", {})),
            "grupos": list(PRESETS.get("grupos", {})),
            "cenarios": list(PRESETS.get("cenarios", {})),
            "acoes_parceiro": [k for k, v in PRESETS.get("acoes", {}).items() if isinstance(v, dict) and v.get("parceiro")],
        }, dumps=lambda o: json.dumps(o, ensure_ascii=False))

    @PromptServer.instance.routes.post("/charlab/open")
    async def charlab_open(request):
        """Abre no explorador uma pasta da lista fixa (botões de setup do painel)."""
        import os
        import subprocess
        import sys
        from pathlib import Path

        import folder_paths
        pasta = (await request.json()).get("folder", "")
        if pasta == "output":
            alvo = Path(folder_paths.get_output_directory()) / "CharLab"
        elif pasta == "charlab":
            alvo = Path(__file__).resolve().parent
        elif pasta in ("checkpoints", "loras", "background_removal", "unet", "text_encoders", "vae"):
            caminhos = folder_paths.folder_names_and_paths.get(pasta, ([],))[0]
            alvo = Path(caminhos[0]) if caminhos else Path(folder_paths.models_dir) / pasta
        else:
            return web.json_response({"error": "unknown folder"}, status=400)
        alvo.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(alvo)
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(alvo)])
        return web.json_response({"ok": True, "path": str(alvo)})

    @PromptServer.instance.routes.get("/charlab/workflow")
    async def charlab_workflow(request):
        """Workflow pronto pelo número (1, 1b, 2...): o painel o abre direto no canvas."""
        from pathlib import Path
        ident = request.query.get("id", "")
        for f in sorted((Path(__file__).resolve().parent / "example_workflows").glob("CharLab *.json")):
            if f.name.split(" ")[1] == ident:
                return web.FileResponse(f)
        return web.Response(status=404)

    @PromptServer.instance.routes.post("/charlab/paleta")
    async def charlab_paleta(request):
        """Anexar paleta: multipart com 'arquivo' (.hex, .gpl, .pal, .txt ou imagem) e 'nome' opcional."""
        import re
        from pathlib import Path

        from .charlab import core
        from .charlab.nodes import PASTA_PALETAS
        dados = await request.post()
        arquivo = dados.get("arquivo")
        if arquivo is None or not hasattr(arquivo, "file"):
            return web.json_response({"erro": "envie o arquivo no campo 'arquivo'"}, status=400)
        try:
            cores = core.parse_palette(arquivo.file.read(), arquivo.filename)
        except ValueError as e:
            return web.json_response({"erro": str(e)}, status=400)
        base = (dados.get("nome") or Path(arquivo.filename).stem).strip()
        nome = re.sub(r"[^\w\-]+", "-", base).strip("-").lower() or "paleta"
        destino = PASTA_PALETAS / f"{nome}.hex"
        destino.write_text("\n".join(f"{r:02x}{g:02x}{b:02x}" for r, g, b in cores) + "\n", encoding="utf-8")
        return web.json_response({"paleta": destino.name, "cores": len(cores)})
    @PromptServer.instance.routes.get("/charlab/biblioteca")
    async def charlab_biblioteca(_request):
        """Personagens guardados: nome, imagens de treino e LoRA treinada (se houver)."""
        from pathlib import Path

        import folder_paths

        from .charlab import biblioteca as bib
        saida = Path(folder_paths.get_output_directory())
        lista_b = []
        for nome in bib.nomes():
            lora = bib.lora_treinada(nome, saida)
            lista_b.append({"nome": nome, "slug": bib.slug(nome), "imagens": [f.name for f in bib.imagens(nome)],
                            "lora": lora.name if lora else None, "gatilho": bib.gatilho(nome)})
        return web.json_response({"personagens": lista_b}, dumps=lambda o: json.dumps(o, ensure_ascii=False))

    @PromptServer.instance.routes.get("/charlab/biblioteca/imagem")
    async def charlab_biblioteca_imagem(request):
        from .charlab import biblioteca as bib
        slug = bib.slug(request.query.get("slug", ""))
        arquivo = request.query.get("arquivo", "")
        caminho = bib.PASTA / slug / "dataset" / arquivo
        if "/" in arquivo or "\\" in arquivo or ".." in arquivo or not caminho.is_file():
            return web.Response(status=404)
        return web.FileResponse(caminho)

    @PromptServer.instance.routes.get("/charlab/prompts")
    async def charlab_prompts(_request):
        """Prompts salvos pelo CharLab Gerar (output/CharLab/prompts/<nome>/*.json), do mais novo para o mais velho."""
        from pathlib import Path

        import folder_paths

        from .charlab.nodes import PASTA_PROMPTS, PASTAS_PROMPTS_LIDAS
        saida = Path(folder_paths.get_output_directory())
        raiz = saida / PASTA_PROMPTS
        todos = [f for p in PASTAS_PROMPTS_LIDAS for f in (saida / p).glob("*/*.json")]
        itens = []
        for f in sorted(todos, key=lambda x: x.stat().st_mtime, reverse=True)[:80]:
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            itens.append({"arquivo": f"{f.parent.name}/{f.name}", **d})
        return web.json_response({"pasta": str(raiz), "prompts": itens}, dumps=lambda o: json.dumps(o, ensure_ascii=False))

    @PromptServer.instance.routes.post("/charlab/biblioteca/apagar")
    async def charlab_biblioteca_apagar(request):
        """Apaga uma imagem de treino (as que não parecem o personagem)."""
        from .charlab import biblioteca as bib
        dados = await request.json()
        slug = bib.slug(dados.get("slug", ""))
        arquivo = dados.get("arquivo", "")
        caminho = bib.PASTA / slug / "dataset" / arquivo
        if "/" in arquivo or "\\" in arquivo or ".." in arquivo or not caminho.is_file():
            return web.json_response({"erro": "imagem não encontrada"}, status=404)
        caminho.unlink()
        return web.json_response({"ok": True})
except Exception as e:  # ComfyUI sem servidor (testes): os nós continuam funcionando
    print(f"[CharLab] rota /charlab/status indisponível: {e}")

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]
