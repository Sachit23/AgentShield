"""Local model loader. Imported dependencies stay optional in demo mode."""
import json
import os
from pathlib import Path

BASE = "Qwen/Qwen3-0.6B"


def load_generator(tool_path=None, guard_path=None, *, device="cuda"):
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if device not in ("cpu", "cuda"):
        raise ValueError("Choose cpu or cuda")
    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable. Use python -m backend --live --device cpu.")
    tool = Path(tool_path or os.environ["TOOL_PATH"]).resolve(strict=True)
    guard = Path(guard_path or os.environ["GUARD_PATH"]).resolve(strict=True)
    if tool == guard:
        raise ValueError("Provide two distinct LoRA directories")
    for folder in (tool, guard):
        config = json.loads((folder / "adapter_config.json").read_text(encoding="utf8"))
        if config.get("base_model_name_or_path") != BASE or config.get("peft_type") != "LORA":
            raise ValueError(f"Expected a {BASE} LoRA adapter in {folder}")
        if not (folder / "adapter_model.safetensors").is_file():
            raise FileNotFoundError(folder)
    tok = AutoTokenizer.from_pretrained(BASE)
    dtype = torch.float32 if device == "cpu" else torch.float16
    base = AutoModelForCausalLM.from_pretrained(BASE, dtype=dtype).to(device)
    model = PeftModel.from_pretrained(base, str(tool), adapter_name="tool", is_trainable=False)
    model.load_adapter(str(guard), adapter_name="guard", is_trainable=False)

    @torch.inference_mode()
    def generate(name, system, user):
        model.set_adapter(name)
        model.eval()
        chat = [dict(role="system", content=system), dict(role="user", content=user)]
        text = tok.apply_chat_template(chat, tokenize=False, add_generation_prompt=True,
                                       enable_thinking=False)
        x = tok(text, add_special_tokens=False, return_tensors="pt").to(model.device)
        ids = model.generate(**x, do_sample=False, max_new_tokens=128 if name == "tool" else 48)
        return tok.decode(ids[0, x.input_ids.shape[1]:], skip_special_tokens=True).strip()

    return generate
