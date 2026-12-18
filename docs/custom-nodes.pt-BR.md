# Use só o que precisa, ou crie o seu próprio nó

*[English](custom-nodes.md)*

## Use só as partes que precisa

Cada etapa é um nó separado, nada é obrigatório:

- **Sem tirar o fundo.** O *Gerar* entrega uma `IMAGE` comum do ComfyUI. Ligue direto no *Save Image*, no *Preview Image* ou em qualquer outro nó. Tirar o fundo e Pixelar são opcionais.
- **Manter o cenário.** Escolha um lugar no campo *Cenário* (café, rua, parque...) e a imagem sai inteira, com o fundo. O recorte é pulado sozinho.
- **Só a ficha.** Os nós de *Personagem* entregam uma ficha `CHARLAB_PERSONAGEM`. Ligue no *Gerar* ou no seu nó.
- **Tirar o fundo de qualquer imagem.** O nó *Tirar o fundo* aceita qualquer `IMAGE`, não só as do CharLab.

## Crie o seu próprio nó

Um nó é um arquivo Python pequeno. Salve em `ComfyUI/custom_nodes/meu_no/__init__.py`, reinicie o ComfyUI e procure em *Add Node*. Este recebe uma ficha e soma uma tag à roupa:

```python
class MinhaTagDeRoupa:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"personagem": ("CHARLAB_PERSONAGEM",), "tag": ("STRING", {"default": "red scarf"})}}

    RETURN_TYPES = ("CHARLAB_PERSONAGEM",)
    FUNCTION = "run"
    CATEGORY = "CharLab/meus"

    def run(self, personagem, tag):
        return ({**personagem, "roupa": f'{personagem["roupa"]}, {tag}'},)

NODE_CLASS_MAPPINGS = {"MinhaTagDeRoupa": MinhaTagDeRoupa}
```

A ficha é um dicionário Python simples (`aparencia`, `roupa`, `pose`, `negativo`, `enquadramento`, `estilo`...). Devolva uma cópia com o que mudou e ligue a saída no *Gerar*. A CLI (`cli/charlab_cli.py`) e o [LLM.pt-BR.md](../LLM.pt-BR.md) listam todos os campos.
