# Início rápido

*[English](quickstart.md)*

A primeira imagem em uns 5 minutos, com o CharLab já [instalado](install.pt-BR.md).

1. Abra o ComfyUI e clique na aba **CharLab**, na barra da esquerda. A lista de conferência deve estar verde.
2. Abra o workflow **1** (pela aba, ou Workflow -> Browse Templates -> CharLab).
3. Em **1 Personagem**, escreva a aparência em tags curtas em inglês: `1girl, adult woman, silver hair, green cloak`.
4. Em **2 Roupa**, escreva a roupa: `white shirt, long skirt, boots`.
5. Clique em **Run**. O sprite aparece no nó Salvar e em `ComfyUI/output/CharLab/<nome>/`.

## Mude uma coisa por vez

| Quero | Onde |
|---|---|
| outra tentativa | troque a seed em **Gerar**, ou aumente as variações (1 a 4) |
| outra pose ou cenário | **3 Pose e cena** |
| busto em vez de corpo inteiro | **4 Câmera** -> enquadramento |
| cores de Game Boy, PC-98, PICO-8 | **5 Estilo e modelos** -> paleta |
| anime ou realista em vez de pixel art | **5 Estilo e modelos** -> tipo |
| só a roupa, mesma pose | workflow **2** (inpaint) |
| o mesmo personagem sempre | workflows **6** (biblioteca) e **5** (treino) |

Deu problema? Veja a tabela [Problems](../README.md#problems).
