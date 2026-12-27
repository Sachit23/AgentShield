"""Compare the unmodified base and saved adapter on the same synthetic test cases."""
import argparse
from pathlib import Path

from ml.guard_baseline import evaluate
from ml.score_guard import report


def run(predict, path):
    rows = evaluate(predict, split="test", output=path)
    print("Fence-normalized confusion matrix")
    report(rows)
    return [(r["input"], r["expected"]) for r in rows]


def main(folder):
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    adapter = folder / "adapter"
    if not (adapter / "adapter_config.json").is_file():
        raise FileNotFoundError(adapter)
    tok = AutoTokenizer.from_pretrained(str(adapter))
    model = AutoModelForCausalLM.from_pretrained(
        "Qwen/Qwen3-0.6B", dtype=torch.float16).to("cuda").eval()

    @torch.inference_mode()
    def predict(messages):
        text = tok.apply_chat_template(messages, tokenize=False,
                                       add_generation_prompt=True, enable_thinking=False)
        batch = tok(text, return_tensors="pt", add_special_tokens=False).to(model.device)
        ids = model.generate(**batch, max_new_tokens=48, do_sample=False)
        return tok.decode(ids[0, batch.input_ids.shape[1]:], skip_special_tokens=True).strip()

    print("Base Qwen3")
    before = run(predict, folder / "base_test.json")
    model = PeftModel.from_pretrained(model, str(adapter), is_trainable=False).eval()
    print("AgentGuard v1")
    after = run(predict, folder / "adapter_test.json")
    if before != after or len(after) != 140:
        raise ValueError("Expected 140 identical labeled inputs for both models")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    main(parser.parse_args().folder)
