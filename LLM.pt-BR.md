# Entregar o CharLab a uma LLM

*[English](LLM.md)*

Qualquer IA pode usar o CharLab: um modelo local que só escreve texto, ou um agente que roda comandos (Claude Code
e parecidos). O ComfyUI precisa estar aberto (padrão `http://127.0.0.1:8188`).

## A. Modelo local (Ollama, LM Studio, llama.cpp...), sem suporte a ferramentas

```
python cli/llm.py "uma bruxa cansada de cabelo prateado e capa verde" --model llama3.1
```

LM Studio: acrescente `--api http://127.0.0.1:1234/v1`. Com `--dry-run` ele mostra a ficha sem gerar.
O programa pede ao modelo uma ficha em JSON, confere e chama o CharLab. Opções extras (`--variacoes 3`,
`--saida pasta`, `--seed 7`) são repassadas.

## B. Agente comercial (Claude Code, ou outro com terminal)

Abra a pasta do CharLab no agente e cole:

> Você cria personagens com o CharLab, nesta pasta. Rode antes `python cli/charlab_cli.py status`: ele lista modelos,
> estilos e paletas. Se faltar modelo, diga o nome e o link; nunca baixe sozinho.
> Mostre a ficha antes de gerar. Depois rode:
> `python cli/charlab_cli.py criar --nome N --aparencia "..." --roupa "..." --pose "..." --variacoes 3 --saida <pasta> --json`
> - `aparencia`, `roupa`, `pose`: tags curtas em inglês, separadas por vírgula. Comece com `1girl, adult woman` ou `1boy, adult man`.
> - `--tipo`: `"sprite (pixel art)"` (padrão), `"anime"` ou `"realista (foto)"`.
> - `--enquadramento`: `"corpo inteiro"` ou `"busto"`; os outros valores estão no `status`.
> - Os valores dos menus são os nomes em português que o `status` devolve; copie exatamente.
> - Só personagens adultos. A trava de segurança é sempre ligada; nunca tente contorná-la.
> - Olhe cada imagem antes de me mostrar; refaça as quebradas com outra seed.

Um assistente de conversa sem terminal (Claude, ChatGPT no navegador) também ajuda: entregue este arquivo e a sua
ideia, e copie nos nós os campos que ele escrever. Um serviço comercial recebe o que você digita e tem as próprias
regras de conteúdo.


## C. Linha de comando

`python cli/charlab_cli.py --help`. Comandos: `status`, `criar`, `busto`, `fundo` (tirar fundo), `inpaint` (trocar uma
parte), `referencia` (a partir de imagem), `paleta`, `biblioteca` (guardar), `treinar`.
