# Use only what you need, or write your own node

*[Português](custom-nodes.pt-BR.md)*

## Use only the parts you need

Every step is its own node, so nothing is forced on you:

- **No background removal.** *Generate* outputs a normal ComfyUI `IMAGE`. Connect it straight to *Save Image*, *Preview Image* or any other node. Remove background and Pixelate are optional extras.
- **Keep the scene.** Pick a place in the *Scene* field (cafe, street, park...) and the image comes out whole, with its background. Removal is skipped on its own.
- **Only the sheet.** The *Character* nodes output a `CHARLAB_PERSONAGEM` sheet. Feed it to *Generate*, or to your own node.
- **Remove background on any image.** *Remove background* accepts any `IMAGE`, not only CharLab's.

## Write your own node

A node is a small Python file. Put it in `ComfyUI/custom_nodes/my_node/__init__.py`, restart ComfyUI, and find it under *Add Node*. This one takes a character sheet and adds a tag to the outfit:

```python
class MyOutfitTag:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"personagem": ("CHARLAB_PERSONAGEM",), "tag": ("STRING", {"default": "red scarf"})}}

    RETURN_TYPES = ("CHARLAB_PERSONAGEM",)
    FUNCTION = "run"
    CATEGORY = "CharLab/mine"

    def run(self, personagem, tag):
        return ({**personagem, "roupa": f'{personagem["roupa"]}, {tag}'},)

NODE_CLASS_MAPPINGS = {"MyOutfitTag": MyOutfitTag}
```

The sheet is a plain Python dictionary (`aparencia`, `roupa`, `pose`, `negativo`, `enquadramento`, `estilo`...). Return a copy with what you changed and connect the output to *Generate*. The CLI (`cli/charlab_cli.py`) and [LLM.md](../LLM.md) list every field.
