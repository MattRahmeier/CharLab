"""Gera locales/en/main.json (nomes, descrições e dicas dos nós em inglês, que o ComfyUI mostra quando o idioma dele é inglês).
Os rótulos dos campos vêm do ROTULOS_EN do web/charlab.js (uma lista só). O que não tem tradução aqui fica em português.

Uso: python tools/make_locales.py   (com o python do ComfyUI ou qualquer python 3.10+; usa stubs, não precisa do ComfyUI)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]
import stubs  # noqa: E402

stubs.instalar()
from charlab import nodes  # noqa: E402

NOMES = {
    "CharLabCorpo": "CharLab 1 · Character (body)", "CharLabRoupa": "CharLab 2 · Outfit",
    "CharLabPose": "CharLab 3 · Pose and scene", "CharLabCamera": "CharLab 4 · Camera",
    "CharLabEstilo": "CharLab 5 · Style and models", "CharLabPersonagem": "CharLab Character (all in one)",
    "CharLabDescrever": "CharLab Describe (text → sheet)", "CharLabGerar": "CharLab Generate",
    "CharLabTirarFundo": "CharLab Remove background", "CharLabPixelar": "CharLab Pixelate",
    "CharLabReferencia": "CharLab Reference image", "CharLabGuardarBiblioteca": "CharLab Save to Library",
    "CharLabDadosTreino": "CharLab Training data", "CharLabCarregarSprite": "CharLab Load Sprite",
    "CharLabInpaint": "CharLab Change a part (inpaint)", "CharLabSalvar": "CharLab Save PNG",
}
DESCRICOES = {
    "CharLabCorpo": "Step 1: who the character is (name, appearance and body). Starts the chain: connect the output to Outfit.",
    "CharLabRoupa": "Step 2: what they wear, how much, and the underwear. Adults only (safety lock is always on).",
    "CharLabPose": "Step 3: pose, action, expression, scene and other characters.",
    "CharLabCamera": "Step 4: shot, angle, focus, lens, camera, filter and color tone.",
    "CharLabEstilo": "Step 5: image type (sprite, anime, realistic), style, palette, size, model and LoRAs. Connect to Generate.",
    "CharLabPersonagem": "The whole character sheet in one node (the chain nodes 1 to 5, together).",
    "CharLabDescrever": "Write the character in your own words; the local Qwen fills appearance, outfit and expression.",
    "CharLabGerar": "Generates the character (raw image) from the sheet. Then: Remove background → Pixelate → Save.",
    "CharLabTirarFundo": "Character mask by the flat background color, with BiRefNet as backup.",
    "CharLabPixelar": "Reduces to true pixel art: one pixel per block, palette, outline, transparent background.",
    "CharLabInpaint": "Redraws only the painted area (e.g. the outfit), keeping the pose pixel by pixel.",
    "CharLabSalvar": "Saves the PNGs to output/CharLab/<name>/.",
    "CharLabReferencia": "Makes the generation follow a reference image (only one you have the right to use).",
    "CharLabGuardarBiblioteca": "Saves the character and its pictures to the library, to keep it consistent and train it.",
    "CharLabDadosTreino": "Hands a library character's pictures and caption to ComfyUI's training nodes.",
    "CharLabCarregarSprite": "Loads a sprite PNG and separates transparency from the painted area.",
}
TOOLTIPS = {
    "tipo": "What to generate: sprite (real pixel art), anime (illustration) or realistic (photo, Krea2). Picks the model, LoRAs and prompt style.",
    "aparencia": "Who they are, body, face, hair and eyes, as English comma-separated tags (Danbooru style): 1girl, solo, adult woman, body, skin, hair, eyes.",
    "roupa": "Top to bottom, each piece with its color, in English: top → bottom → socks → shoes → accessories.",
    "nivel_roupa": "Amount of clothing: 2 swimwear, 3 light, 4 full. Adults only.",
    "pose_corpo": "Whole-body pose (crouching, kneeling, lying, picking something up...).",
    "acao": "Action, separate from the pose. Adults only.",
    "cenario": "Where the scene happens. 'nenhum' = flat background that Remove Background cuts out.",
    "grupo": "How many characters in the image. All adults.",
    "expressao": "Facial expression.",
    "enquadramento": "Full body, bust, selfies, posed photo, tripod photo or candid. The crop and camera position are automatic.",
    "angulo": "Camera angle, added to the shot type.",
    "foco": "What is highlighted in the photo. 'automático' = the shot's crop.",
    "estilo": "Style tag set (presets.json).",
    "paleta": "Free colors, a console system (Game Boy, NES, SNES...) or a .hex palette.",
    "resolucao": "How many pixels the sprite has.",
    "fundo": "Flat color the model draws on; Remove Background cuts by that color.",
    "contorno": "Dark colored outline on the silhouette.",
    "detalhes": "Keep small details when reducing: 0 = median color of each block; 0.2 to 0.35 keeps eyes, mouth, buckles.",
    "negativo": "What to avoid, only for this character (e.g. green hair).",
    "modelo": "Drawing model (checkpoint).",
    "lora": "Pixel-art LoRA.",
    "avancado": "Off: size, grid and colors are automatic. On: shows the manual fields.",
    "nome": "Character name (becomes the folder in output/CharLab and the library name).",
    "biblioteca": "Saved character: appearance, style and models come from the library (and its trained LoRA).",
    "personagem": "Sheet from the previous node of the chain. Unconnected: defaults.",
    "seed": "Variation number: change it for another result.",
    "variacoes": "How many options to generate at once.",
    'corpo': 'Turn on to use the body sliders below.',
    'corpo_pernas': 'Negative: shorter. Positive: longer.',
    'corpo_coxas': 'Thigh thickness, -1 to 1.',
    'corpo_bunda': 'Butt size, -1 to 1.',
    'corpo_seios': 'Breast size, -1 to 1.',
    'corpo_gordura': 'Negative: thinner. Positive: heavier.',
    'corpo_musculos': 'Muscle definition, -1 to 1.',
    'intima_tipo': "Underwear for levels 1 and 2. 'custom' opens a text field.",
    'roupa_intima': "Underwear in English tags, when 'custom' is picked.",
    'pose': 'Extra pose and action tags in English.',
    'objeto': 'Only for poses with an object: what is held or used, in English.',
    'parceiro': 'Only for two-person actions: the other character, in English tags.',
    'gesto_maos': 'Hand gesture.',
    'outros': 'For 2 or 3 characters: one line per extra character, in English tags.',
    'companheiro_1': 'A saved character that joins the scene, by name.',
    'companheiro_2': 'Another saved character.',
    'foco_outro': 'Only with highlight = other: describe it in English tags.',
    'lente': 'Lens: changes perspective and blur.',
    'camera': 'Camera that took the picture. Works best in realistic.',
    'filtro': 'Color or light filter.',
    'tom': 'Overall color tone.',
    'forca_lora': 'Strength of the pixel-art LoRA.',
    'lora_extra': "A second LoRA on top.",
    'forca_lora_extra': 'Strength of the second LoRA.',
    'largura': 'Final width in px. 0 = automatic.',
    'altura': 'Final height in px. 0 = automatic.',
    'ocupar': 'Bust only: how much of the height the picture fills.',
    'grade': "Size of the model's fake pixel. 0 = detect.",
    'cores_max': 'Color limit of the sprite. 0 = automatic.',
    'ver_roupa': 'Show or hide the outfit fields. Does not change the result.',
    'ver_pose': 'Show or hide the pose fields.',
    'ver_cena': 'Show or hide the camera and scene fields.',
    'ver_estilo': 'Show or hide the style fields.',
    'ver_modelos': 'Show or hide the model fields.',
    'extra_positivo': 'Extra tags for this generation only.',
    'extra_negativo': 'Extra things to avoid in this generation only.',
    'atualizar_ficha': 'Overwrite the saved identity with the current sheet.',
    'lado': 'Training image size in px.',
    'modo': 'img2img copies colors and composition; ip-adapter copies the look without the pose.',
    'forca': 'How strongly this applies.',
    'imagem': 'Input image.',
    'imagens': 'Images to keep.',
    'recorte_por_cor': 'Cut out by the flat background color; off = BiRefNet only.',
    'modelo_fundo': 'Background removal model.',
    'mascara': 'Character mask.',
    'ampliar_previa': 'Preview zoom.',
    'area_arquivo': 'Optional mask file, used by the command line.',
    'image': 'Sprite PNG. Paint the area with the Mask Editor.',
    'novo': 'What to draw in the painted area, in English tags.',
    'evitar': 'What must not appear.',
    'crescer': 'How many px the area may grow outside the silhouette.',
    'ampliado': 'Also save an enlarged copy (x times).',
    'recortar': 'Trim empty space around the sprite.',
    'sprite': 'Pixel-art sprite.',
    'alfa': 'Transparency mask.',
    'area_pintada': 'Area painted in the Mask Editor.',
    'descricao': 'The character, in your own words.',
    'referencia': 'Reference image settings.',
}


SAIDAS = {"alfa": "alpha", "area_pintada": "painted area", "bruto": "raw", "imagem": "image", "imagens": "images",
          "legenda": "caption", "mascara": "mask", "medidas": "stats", "personagem": "character", "prefixo": "prefix",
          "previa": "preview", "referencia": "reference", "texto": "text"}


NOMES_CAMPOS = {"ver_roupa": "outfit fields", "ver_pose": "pose fields", "ver_cena": "camera and scene fields",
                "ver_estilo": "style fields", "ver_modelos": "model fields", "sprite": "sprite", "image": "image"}


def rotulos_en() -> dict[str, str]:
    js = (RAIZ / "web" / "charlab.js").read_text(encoding="utf-8")
    bloco = js.split("const ROTULOS_EN = {", 1)[1].split("};", 1)[0]
    return dict(re.findall(r'(\w+):\s*"([^"]*)"', bloco))


def main() -> None:
    rot = rotulos_en()
    defs = {}
    for classe, nome in NOMES.items():
        no = nodes.NODE_CLASS_MAPPINGS[classe]
        entradas = {}
        tipos = no.INPUT_TYPES()
        for grupo in ("required", "optional"):
            for campo in tipos.get(grupo, {}):
                item = {k: v for k, v in (("name", rot.get(campo) or NOMES_CAMPOS.get(campo) or SAIDAS.get(campo)),
                                            ("tooltip", TOOLTIPS.get(campo))) if v}
                if item:
                    entradas[campo] = item
        saidas = {str(i): {"name": SAIDAS.get(n, n)} for i, n in enumerate(getattr(no, "RETURN_NAMES", ()))}
        defs[classe] = {"display_name": nome, **({"description": DESCRICOES[classe]} if classe in DESCRICOES else {}),
                        "inputs": entradas, "outputs": saidas}
    destino = RAIZ / "locales" / "en" / "main.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps({"nodeDefs": defs}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("ok", destino, len(defs), "nós")


if __name__ == "__main__":
    main()
