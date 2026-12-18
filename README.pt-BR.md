# CharLab

Crie personagens para jogos e visual novels dentro do ComfyUI, sem montar workflow: **sprites em pixel art de
verdade**, ilustrações anime ou retratos realistas, a partir de uma descrição curta e alguns menus. Roda no seu
computador.

**Só adultos.** Todo personagem é adulto e a trava de segurança não tem como desligar.

**[English](README.md)** · [Início rápido](docs/quickstart.pt-BR.md) · [Instalação](docs/install.pt-BR.md) · [Entregar a uma LLM](LLM.pt-BR.md) · [Seus próprios nós](docs/custom-nodes.pt-BR.md)

> **Procurando a edição adulta (18+)?** Ela tem opções explícitas e não é publicada aqui. Pode ser adquirida com o criador, sob consulta: mathias.gomesrah@gmail.com.

## Exemplos

<img src="docs/gallery/textura.png" height="260" alt="textura"> <img src="docs/gallery/anime.png" height="260" alt="anime"> <img src="docs/gallery/real.png" height="260" alt="real"> <img src="docs/gallery/knight.png" height="260" alt="knight"> <img src="docs/gallery/detective.png" height="260" alt="detective"> <img src="docs/gallery/gameboy.png" height="260" alt="gameboy">

<img src="docs/gallery/cena-floresta.png" height="260" alt="cena-floresta"> <img src="docs/gallery/cena-cafe.png" height="260" alt="cena-cafe"> <img src="docs/gallery/cena-rua-noite.png" height="260" alt="cena-rua-noite"> <img src="docs/gallery/cena-biblioteca.png" height="260" alt="cena-biblioteca">

**Trocar a roupa, mantendo a pose** (*Trocar uma parte (inpaint)*: pinte a área e receba novas versões):

<img src="docs/gallery/inpaint.png" width="720" alt="Área pintada, original e dois resultados do inpaint">

**[Galeria completa, com os campos usados](docs/GALLERY.pt-BR.md)**

![Os nós do CharLab](docs/img/nodes.png)

<img src="docs/img/tab.png" width="370" alt="Aba CharLab">

## Para que serve

- Criar um personagem original, de corpo inteiro ou busto, com pose, expressão, roupa, câmera e cenário.
- Sair com um PNG transparente numa paleta fixa (Game Boy, NES, SNES, PC-98, PICO-8... ou a sua).
- Trocar só uma parte (a roupa, por exemplo) mantendo o resto idêntico, pixel a pixel.
- Repetir o mesmo personagem: guarde na biblioteca e treine uma LoRA (um modelinho) dele.

![Troca de roupa por inpaint](docs/inpaint.png)

## Requisitos

- **[ComfyUI Desktop](https://www.comfy.org/download)** para Windows, versão recente (testado na 0.48). Instale e abra
  uma vez antes do CharLab. Ele já traz o Python: não precisa instalar mais nada.
- **Placa NVIDIA** com 8 GB de VRAM ou mais (recomendado).
- **Cerca de 8 GB livres** para os três modelos obrigatórios, além do próprio ComfyUI.
- **Internet** só para baixar o ComfyUI, o CharLab e os modelos. Depois funciona offline.
- Opcionais: Krea2 (tipo realista e *Descrever*), ComfyUI_IPAdapter_plus, ComfyUI-ppm, e Ollama ou LM Studio para
  usar o CharLab com uma IA local.

Linux e macOS não foram testados: use um ComfyUI instalado à mão, Python 3.10+ e `curl`.

## Instalar (2 cliques)

1. Baixe o zip e descompacte.
2. Dê dois cliques em **`Install CharLab.bat`**. Ele acha o ComfyUI, copia o CharLab e, se faltar modelo,
   pergunta se quer baixar (uns 7,6 GB; se cair, continua de onde parou). Nada é baixado sem o seu "s".

Depois reinicie o ComfyUI e abra a aba **CharLab**, na barra da esquerda. Ela mostra o que está pronto, tem o link
do que falta e abre o workflow com um clique. No topo, troque para **PT**.

Os modelos, suas pastas e licenças estão na tabela do [README em inglês](README.md#models).

## Como funciona

Você preenche a **ficha** do personagem. O CharLab monta o prompt, o modelo desenha sobre uma cor lisa, o fundo é
removido e, no sprite, a imagem vira pixel art de verdade (1 pixel por bloco, paleta, contorno).

```
1 Personagem -> 2 Roupa -> 3 Pose e cena -> 4 Câmera -> 5 Estilo e modelos
        -> Gerar -> Tirar Fundo -> Pixelar -> Salvar
```

Cada nó tem padrões bons: preencha só o que quiser mudar. As imagens saem em `ComfyUI/output/CharLab/<nome>/`.

Cada etapa é opcional: o *Gerar* entrega uma imagem comum, então dá para pular *Tirar o fundo* e *Pixelar*, manter o cenário ou escrever [o seu próprio nó](docs/custom-nodes.pt-BR.md).

## Como escrever o prompt

Tags curtas em inglês, uma ideia cada: `1girl, adult woman, silver hair, green eyes`. Ordem: quem, aparência,
roupa, pose, lugar. O que não quer vai em **evitar**.

Não pixelize duas vezes: deixe a *força do estilo extra* baixa (uns 0,3) com tamanho *alta* e deixe o nó Pixelar fazer o trabalho. Estilo forte somado ao nó queima a imagem. As cenas da [galeria](docs/GALLERY.pt-BR.md) usam essa receita. Para reforçar: `(red eyes:1.3)`. Em imagens realistas, "mature", "30 years old" e cabelo prata ou branco fazem o modelo desenhar uma mulher mais velha: escreva `young adult woman, 25 years old, youthful face` e ponha `old, elderly, wrinkles` em **evitar**. Deixe a seed parada para
comparar uma mudança e troque-a para outra variação.

## O mesmo personagem sempre

Rode o workflow 6 algumas vezes, apague as imagens que não parecem o personagem (aba CharLab -> Biblioteca), fique
com 10 a 20 boas e rode o workflow 5 (cerca de 1 hora numa RTX 3060).

## Apoie

O CharLab é gratuito. Doações pelo [Ko-fi](https://ko-fi.com/mathiasrahmeier) ou pelo PayPal (`mathias.gomesrah@gmail.com`) servem para melhorar o workflow e o aplicativo.

[![Apoie no Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/mathiasrahmeier)

## Usar com outra IA

Um modelo local (Ollama, LM Studio) ou um agente que roda comandos também cria personagens: veja [LLM.pt-BR.md](LLM.pt-BR.md).
