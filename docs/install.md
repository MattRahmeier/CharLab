# Installation

*[Português](install.pt-BR.md)*

## 1. Before you start

- [ComfyUI Desktop](https://www.comfy.org/download) for Windows (tested on 0.48). Install it and **open it once**.
- NVIDIA GPU with 8 GB of VRAM or more, and about 8 GB of free disk for the models.

## 2. Install CharLab (pick one)

**Zip (easiest).** Download the zip, extract it and double-click `Install CharLab.bat`. Answer `y` if you want it to
download the missing models (about 7.6 GB, resumable).

**Git.** Inside `ComfyUI/custom_nodes`:

```
git clone <this repository's address> charlab
```

then run `python charlab/deploy.py check` to see which models are missing.

**Other ComfyUI folder, Linux or macOS (untested):** `python deploy.py install --comfy /path/to/ComfyUI`.

## 3. Models

The [table in the README](../README.md#models) says what each file is, where it goes and where it comes from.
After copying a model by hand, press **R** in ComfyUI.

## 4. Check

Restart ComfyUI. The **CharLab** tab appears in the left sidebar; green items are ready. Then follow the
[quickstart](quickstart.md).

## Update or remove

Update: run the installer again (or `git pull`). Remove: delete `ComfyUI/custom_nodes/charlab`. Your pictures stay
in `ComfyUI/output/CharLab`.
