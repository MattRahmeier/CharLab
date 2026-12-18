# Quickstart

*[Português](quickstart.pt-BR.md)*

First picture in about 5 minutes, once CharLab is [installed](install.md).

1. Open ComfyUI and click the **CharLab** tab in the left sidebar. The checklist must be green.
2. Open **1 Create a character** (in that tab, or Workflow -> Browse Templates -> CharLab).
3. In **1 Character**, write the look in short English tags: `1girl, adult woman, silver hair, green cloak`.
4. In **2 Outfit**, write the clothes: `white shirt, long skirt, boots`.
5. Press **Run**. The sprite appears on the Save node and in `ComfyUI/output/CharLab/<name>/`.

## Change one thing at a time

| I want | Where |
|---|---|
| another try | change the seed on **Generate**, or raise the number of variations (1 to 4) |
| another pose or scene | **3 Pose and scene** |
| bust instead of full body | **4 Camera** -> shot type |
| Game Boy, PC-98, PICO-8 colors | **5 Style and models** -> palette |
| anime or realistic instead of pixel art | **5 Style and models** -> type |
| only the outfit, same pose | workflow **2 Change an outfit** |
| the same character again and again | workflows **6** (library) and **5** (train) |

Menu problems: see [Problems](../README.md#problems).
