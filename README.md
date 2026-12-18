# CharLab

Make game and visual-novel characters inside ComfyUI, without building a workflow: **real pixel-art sprites**,
anime illustrations or realistic portraits, from a short description and a few menus. Runs on your own computer.

**Adults only.** Every character is an adult and the safety lock cannot be turned off.

**[Português](README.pt-BR.md)** · [Quickstart](docs/quickstart.md) · [Installation](docs/install.md) · [Handoff to an LLM](LLM.md) · [Your own nodes](docs/custom-nodes.md)

> **Looking for the adult (18+) edition?** It includes explicit options and is not published here. It can be obtained from the creator on request: mathias.gomesrah@gmail.com.

## Examples

<img src="docs/gallery/textura.png" height="260" alt="textura"> <img src="docs/gallery/anime.png" height="260" alt="anime"> <img src="docs/gallery/real.png" height="260" alt="real"> <img src="docs/gallery/knight.png" height="260" alt="knight"> <img src="docs/gallery/detective.png" height="260" alt="detective"> <img src="docs/gallery/gameboy.png" height="260" alt="gameboy">

<img src="docs/gallery/cena-floresta.png" height="260" alt="cena-floresta"> <img src="docs/gallery/cena-cafe.png" height="260" alt="cena-cafe"> <img src="docs/gallery/cena-rua-noite.png" height="260" alt="cena-rua-noite"> <img src="docs/gallery/cena-biblioteca.png" height="260" alt="cena-biblioteca">

**Change an outfit, keep the pose** (*Change a part (inpaint)*: paint the area, get new versions):

<img src="docs/gallery/inpaint.png" width="720" alt="Painted area, original, two inpaint results">

**[Full gallery, with the fields used](docs/GALLERY.md)**

![The CharLab nodes](docs/img/nodes.png)

<img src="docs/img/tab.png" width="370" alt="CharLab tab">

## What it is for

- Create an original character: full body or bust, with pose, expression, outfit, camera and scene.
- Get a transparent PNG sprite in a fixed palette (Game Boy, NES, SNES, PC-98, PICO-8... or your own).
- Change only one part (the outfit, say) and keep everything else identical, pixel by pixel.
- Keep the same character across images: save it to a library and train a small model (LoRA) of it.

![Outfit change with inpaint](docs/inpaint.png)

## Requirements

- **[ComfyUI Desktop](https://www.comfy.org/download)** for Windows, recent version (tested on 0.48). Install it and open
  it once before installing CharLab. It brings its own Python: nothing else to install.
- **NVIDIA GPU** with 8 GB of VRAM or more (recommended).
- **About 8 GB of free disk** for the three required models, plus ComfyUI itself.
- **Internet** only to get ComfyUI, CharLab and the models. After that it runs offline.
- Optional: Krea2 (realistic type and *Describe*), ComfyUI_IPAdapter_plus, ComfyUI-ppm, and Ollama or LM Studio to
  drive CharLab from a local AI.

Linux and macOS are untested: use a manual ComfyUI install, Python 3.10+ and `curl`.

## Install (2 clicks)

1. Download the zip and extract it.
2. Double-click **`Install CharLab.bat`**. It finds ComfyUI, copies CharLab and, if models are missing, asks
   whether to download them (about 7.6 GB, resumable). Nothing is downloaded without your "y".

Then restart ComfyUI and open the **CharLab** tab in the left sidebar. Its checklist shows what is ready, links what
is missing and opens the ready-made workflow with one click.

Elsewhere: `python deploy.py install --comfy /path/to/ComfyUI`.

### Models

| Used for | File | Folder in `ComfyUI/models` | Source |
|---|---|---|---|
| drawing | `animagine-xl-4.0-opt.safetensors` | `checkpoints` | [Animagine XL 4.0](https://huggingface.co/cagliostrolab/animagine-xl-4.0) |
| pixel-art style | `pixel-art-xl.safetensors` | `loras` | [pixel-art-xl](https://huggingface.co/nerijs/pixel-art-xl) |
| background removal | `birefnet.safetensors` | `background_removal` | [BiRefNet](https://huggingface.co/Comfy-Org/BiRefNet) |

Optional extras, installed by you: Krea2 for the *realistic* type,
[ComfyUI_IPAdapter_plus](https://github.com/cubiq/ComfyUI_IPAdapter_plus) for face/outfit reference, and
ComfyUI-ppm for two or more characters in separate regions. Each model has its own license: read it before you
publish or sell images.

## How it works

You fill a **character sheet**. CharLab turns it into a prompt, the model draws it on a flat color, the background
is removed and, for sprites, the picture is reduced to true pixel art (one pixel per block, palette, outline).

```
1 Character -> 2 Outfit -> 3 Pose and scene -> 4 Camera -> 5 Style and models
        -> Generate -> Remove background -> Pixelate -> Save
```

| Node | What it does |
|---|---|
| 1 Character | Name, appearance, body sliders, or a character from the library. |
| 2 Outfit | Clothes, amount of clothing, underwear. |
| 3 Pose and scene | Pose, action, hands, expression, scene, companions. |
| 4 Camera | Shot type, angle, highlight, lens, camera, filter, color tone. |
| 5 Style and models | Sprite, anime or realistic; pixel style, palette, size, model, LoRAs. |
| Character (all in one) | Nodes 1 to 5 in a single node. |
| Generate | 1 to 4 variations. |
| Remove background / Pixelate / Save | Cut out, turn into pixel art, write the PNGs. |
| Load Sprite / Change a part (inpaint) | Paint an area and redraw only that. |
| Reference image | Follow a picture you have the right to use. |
| Describe (text to sheet) | A local Qwen model fills the sheet from plain text. |
| Save to Library / Training data | Keep a character and train it. |

Images go to `ComfyUI/output/CharLab/<name>/`, together with an enlarged copy.

Every step is optional: *Generate* outputs a normal image, so you can skip *Remove background* and *Pixelate*, keep a scene background, or write [your own node](docs/custom-nodes.md).

## Ready-made workflows

In the CharLab tab, or **Workflow -> Browse Templates -> CharLab**:
1 Create a character, 2 Change an outfit, 3 Remove background and pixelate, 4 From a reference image,
5 Train a character, 6 Create for the library, 7 Create from a description.

## Writing prompts

Use short English tags, one idea each: `1girl, adult woman, silver hair, green eyes`. Order: who, look, outfit,
pose, place. Put what you do not want in **avoid**. Weigh a tag with `(red eyes:1.3)`. In realistic images, "mature", "30 years old" and silver or white hair make the model draw an older woman: write `young adult woman, 25 years old, youthful face` and put `old, elderly, wrinkles` in **avoid**.

Do not pixelate twice: keep *extra style strength* low (about 0.3) with size *high*, and let the Pixelate node do the work. A strong style on top of the node fries the picture. The scene pictures in the [gallery](docs/GALLERY.md) use this recipe. Do not over-pixelate: keep *extra style strength* low (about 0.3) and size *high*, and let the Pixelate node do the work, or the picture is pixelated twice and looks fried. Keep the seed to compare
one change; change it for a new variation. The menus handle pose and camera for you.

## Same character every time

Run workflow 6 a few times, delete the pictures that do not look like the character (CharLab tab -> Library), keep
10 to 20 good ones and run workflow 5. About 1 hour on an RTX 3060. Then pick the character in the **saved
character** field.

## Use it from another AI

A local model (Ollama, LM Studio) or a command-running agent can create characters. See [LLM.md](LLM.md).

## Language

Switch **EN / PT** at the top of the CharLab tab (fields, menus and help). Node titles and tooltips follow ComfyUI's
own language setting.

## Problems

| Symptom | Fix |
|---|---|
| Nodes do not appear | Restart ComfyUI and check `ComfyUI/custom_nodes/charlab` exists. |
| "missing model" | Run the installer again, or use the links in the CharLab tab; then press R in ComfyUI. |
| Refused for safety | A field mentions a minor or a childlike term. Describe an adult. |
| Wrong colors | Add the unwanted color to **avoid**. |

## Support

CharLab is free. Donations on [Ko-fi](https://ko-fi.com/mathiasrahmeier) or PayPal (`mathias.gomesrah@gmail.com`) go toward improving the workflow and the app.

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/mathiasrahmeier)

## Development

`python tests/test_prompts.py`, `test_core.py`, `test_deploy.py`, `test_llm.py`.
`python tools/make_workflows.py` rebuilds the workflows, `tools/make_locales.py` the English node names,
`python deploy.py package` the zip.

Palette credits: [palettes/CREDITOS.md](palettes/CREDITOS.md).
