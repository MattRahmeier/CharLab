# Instalação

*[English](install.md)*

## 1. Antes de começar

- [ComfyUI Desktop](https://www.comfy.org/download) para Windows (testado na 0.48). Instale e **abra uma vez**.
- Placa NVIDIA com 8 GB de VRAM ou mais, e uns 8 GB livres para os modelos.

## 2. Instalar o CharLab (escolha um)

**Zip (mais fácil).** Baixe o zip, descompacte e dê dois cliques em `Install CharLab.bat`. Responda `s` se quiser
baixar os modelos que faltam (uns 7,6 GB; se cair, continua de onde parou).

**Git.** Dentro de `ComfyUI/custom_nodes`:

```
git clone <endereço deste repositório> charlab
```

e rode `python charlab/deploy.py check` para ver o que falta.

**Outra pasta do ComfyUI, Linux ou macOS (não testados):** `python deploy.py install --comfy /caminho/do/ComfyUI`.

## 3. Modelos

A [tabela do README](../README.md#models) diz o que é cada arquivo, onde vai e de onde vem.
Depois de copiar um modelo à mão, aperte **R** no ComfyUI.

## 4. Conferir

Reinicie o ComfyUI. A aba **CharLab** aparece na barra da esquerda; o que está verde está pronto. Siga então o
[início rápido](quickstart.pt-BR.md).

## Atualizar ou remover

Atualizar: rode o instalador de novo (ou `git pull`). Remover: apague `ComfyUI/custom_nodes/charlab`. Suas imagens
continuam em `ComfyUI/output/CharLab`.
