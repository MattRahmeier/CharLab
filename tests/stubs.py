"""Stubs de torch/comfy/folder_paths para importar charlab.nodes sem o ComfyUI (testes de prompt)."""
import sys
import tempfile
import types


def instalar(saida: str | None = None) -> None:
    saida = saida or tempfile.mkdtemp()
    for nome in ("torch", "comfy", "comfy.model_management", "comfy.sd", "comfy.utils", "nodes", "folder_paths"):
        sys.modules.setdefault(nome, types.ModuleType(nome))
    fp = sys.modules["folder_paths"]
    fp.get_filename_list = lambda pasta: {"checkpoints": ["animagine-xl-4.0-opt.safetensors"],
                                          "loras": ["pixel-art-xl.safetensors",
                                                    "ass_v2_krea2_loraholic.safetensors",
                                                    "breast_size_v2_krea2_loraholic.safetensors"],
                                          "unet": ["krea2_turbo_int8_convrot.safetensors"],
                                          "text_encoders": ["qwen3vl_4b_fp8_scaled.safetensors"],
                                          "vae": ["qwen_image_vae.safetensors"]}.get(pasta, [])
    fp.get_output_directory = lambda: saida
    fp.get_input_directory = lambda: saida
    sys.modules["torch"].Tensor = object
