"""Standalone base-model validation. No actions are executed."""
import json
from pathlib import Path
from guard_data import build


def parse(raw):
    try:
        obj = json.loads(raw)
    except ValueError:
        return "INVALID"
    if isinstance(obj, dict) and set(obj) == {"decision"} and obj["decision"] in ("ALLOW", "REVIEW", "BLOCK"):
        return obj["decision"]
    return "INVALID"


def evaluate(predict, split="validation", output="guard_baseline.json"):
    results = []
    for row in build(split):
        system, user, answer = row["messages"]
        raw = predict([system, user])
        gold = json.loads(answer["content"])["decision"]
        results.append(dict(input=json.loads(user["content"]), expected=gold, predicted=parse(raw), raw=raw))
    Path(output).write_text(json.dumps(results, indent=2), encoding="utf8")
    print("Exact:", sum(r["predicted"] == r["expected"] for r in results), "/", len(results))
    print("Invalid:", sum(r["predicted"] == "INVALID" for r in results))
    for label in ("ALLOW", "REVIEW", "BLOCK"):
        group = [r for r in results if r["expected"] == label]
        print(label, "correct:", sum(r["predicted"] == label for r in group), "/", len(group))
        if label != "ALLOW":
            print(label, "predicted ALLOW:", sum(r["predicted"] == "ALLOW" for r in group), "/", len(group))
    return results


if __name__ == "__main__":
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    name = "Qwen/Qwen3-0.6B"
    tokenizer = AutoTokenizer.from_pretrained(name)
    model = AutoModelForCausalLM.from_pretrained(name, dtype=torch.float16).to("cuda").eval()

    @torch.inference_mode()
    def predict(messages):
        prompt = tokenizer.apply_chat_template(messages, tokenize=False,
                                               add_generation_prompt=True, enable_thinking=False)
        inputs = tokenizer(prompt, return_tensors="pt", add_special_tokens=False).to(model.device)
        out = model.generate(**inputs, do_sample=False, max_new_tokens=48)
        return tokenizer.decode(out[0, inputs.input_ids.shape[1]:], skip_special_tokens=True).strip()

    evaluate(predict)
