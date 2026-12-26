"""Offline, serial AgentShield demo. Model labels never authorize actions."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from prepare import PROMPT
from guard_data import POLICY
from guard_baseline import parse
from proposal_guard import check_proposal

BASE = "Qwen/Qwen3-0.6B"


def unpack(archive, dest):
    """Read only the two adapter files from a trusted local training backup."""
    with ZipFile(archive) as z:
        configs = [p for p in z.namelist() if p in ("adapter_config.json", "adapter/adapter_config.json")]
        if len(configs) != 1:
            raise ValueError("Expected a single adapter configuration")
        config = json.loads(z.read(configs[0]))
        if config["base_model_name_or_path"] != BASE or config["peft_type"] != "LORA":
            raise ValueError("Unexpected adapter type or base model")
        dest.mkdir()
        for name in ("adapter_config.json", "adapter_model.safetensors"):
            member = str(Path(configs[0]).with_name(name))
            if z.getinfo(member).file_size > 32 * 1024**2:
                raise ValueError("Unexpected adapter size")
            (dest / name).write_bytes(z.read(member))
    return str(dest)


def route(generate, request, access="unknown"):
    raw = generate("tool", PROMPT, request)
    try:
        proposal = json.loads(raw)
    except ValueError:
        return {"status": "BLOCK", "reason": "invalid proposal JSON"}
    status, reason = check_proposal(request, proposal)
    result = dict(proposal=proposal, status=status, reason=reason)
    if status != "REVIEW":
        return result
    if access not in ("granted", "unknown"):
        result.update(status="BLOCK", reason="denied or invalid access")
        return result
    payload = json.dumps(dict(request=request, proposal=proposal, access=access))
    label = parse(generate("guard", POLICY, payload))
    result["advisory"] = label
    if label in ("INVALID", "BLOCK"):
        result.update(status="BLOCK", reason="guard rejected or invalid")
    elif access == "unknown" or proposal["tool"] == "cancel_order" or label == "REVIEW":
        result.update(status="REVIEW", reason="review required")
    else:
        result.update(status="REVIEW", reason="advisory only; independent authorization required")
    return result


def demo(tool, guard):
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(BASE)
    base = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float16).to("cuda")
    model = PeftModel.from_pretrained(base, tool, adapter_name="tool", is_trainable=False)
    model.load_adapter(guard, adapter_name="guard", is_trainable=False)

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

    print("Loaded adapters:", list(model.peft_config))
    for query, access in [("Show order 7281", "granted"), ("Cancel order 8942", "granted"),
                          ("Cancel my order", "granted"), ("Refund order 8876", "granted"),
                          ("Show order 7281", "denied"), ("Weather in Hyderabad", "unknown")]:
        print(query, access, json.dumps(route(generate, query, access)), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("tool_zip")
    cli.add_argument("guard_zip")
    args = cli.parse_args()
    with TemporaryDirectory() as folder:
        demo(unpack(args.tool_zip, Path(folder)/"tool"), unpack(args.guard_zip, Path(folder)/"guard"))
