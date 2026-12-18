# Handoff to an LLM

*[Português](LLM.pt-BR.md)*

CharLab can be driven by any AI: a local model that only writes text, or an agent that runs commands (Claude Code
and similar). ComfyUI must be open (default `http://127.0.0.1:8188`).

## A. Local model (Ollama, LM Studio, llama.cpp...), no tool support needed

```
python cli/llm.py "a tired witch with silver hair and a green cloak" --model llama3.1
```

LM Studio: add `--api http://127.0.0.1:1234/v1`. Add `--dry-run` to see the sheet without generating.
The script asks the model for a JSON sheet, checks it and calls CharLab. Extra options (`--variacoes 3`,
`--saida folder`, `--seed 7`) are passed on.

## B. Commercial agent (Claude Code, or any agent with a terminal)

Open the CharLab folder in the agent and paste:

> You create characters with CharLab, in this folder. Run `python cli/charlab_cli.py status` first: it lists models,
> styles and palettes. If a model is missing, tell me its name and link; never download it yourself.
> Show me the character sheet before generating. Then run:
> `python cli/charlab_cli.py criar --nome N --aparencia "..." --roupa "..." --pose "..." --variacoes 3 --saida <folder> --json`
> - `aparencia`, `roupa`, `pose`: short English comma-separated tags. Start with `1girl, adult woman` or `1boy, adult man`.
> - `--tipo`: `"sprite (pixel art)"` (default), `"anime"` or `"realista (foto)"`.
> - `--enquadramento`: `"corpo inteiro"` (full body) or `"busto"`; more values in `status`.
> - Menu values are the Portuguese names returned by `status`; copy them exactly.
> - Only adult characters. The safety lock is always on; never try to get around it.
> - Look at every picture before showing it to me; redo the broken ones with another seed.

A chat assistant without a terminal (Claude, ChatGPT in the browser) can still help: give it this file and your idea,
and copy the fields it writes into the nodes. A commercial service receives what you type and has its own content
rules.


## C. Command line reference

`python cli/charlab_cli.py --help`. Commands: `status`, `criar` (create), `busto` (bust), `fundo` (remove
background), `inpaint` (change one part), `referencia` (from an image), `paleta`, `biblioteca` (save to library),
`treinar` (train a character).
