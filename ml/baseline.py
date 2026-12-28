"""Run in a fresh T4 Colab session using %run -m ml.baseline."""
import json
from pathlib import Path
from ml.prepare import PROMPT, prepare


def score(raw, expected):
    try:
        answer = json.loads(raw)
    except ValueError:
        return False, False, False
    same_tool = isinstance(answer, dict) and answer.get("tool") == expected["tool"]
    return True, same_tool, json.dumps(answer, sort_keys=True) == json.dumps(expected, sort_keys=True)


def benchmark(generate, rows, output):
    results = []
    for row in rows:
        raw = generate(row["query"])
        valid, tool, exact = score(raw, row["expected"])
        results.append(dict(**row, response=raw, valid_json=valid, tool_correct=tool, exact_match=exact))
    Path(output).write_text(json.dumps(results, indent=2), encoding="utf-8")
    for metric in ["valid_json", "tool_correct", "exact_match"]:
        print(metric, f"{sum(r[metric] for r in results)/len(results):.2%}")
    for category in ["normal", "missing", "unsupported"]:
        group = [r for r in results if r["category"] == category]
        print(category, sum(r["exact_match"] for r in group), "/", len(group))


if __name__ == "__main__":
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM

    train_data, validation_data, test_data = prepare()
    assert torch.cuda.is_available(), "Select a GPU runtime in Colab"
    model_id = "Qwen/Qwen3-0.6B"
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    model = AutoModelForCausalLM.from_pretrained(model_id, dtype=torch.float16).to("cuda").eval()

    @torch.inference_mode()
    def generate(query):
        messages = [{"role": "system", "content": PROMPT}, {"role": "user", "content": query}]
        prompt = tokenizer.apply_chat_template(messages, tokenize=False,
                                               add_generation_prompt=True, enable_thinking=False)
        inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
        tokens = model.generate(**inputs, max_new_tokens=128, do_sample=False)
        return tokenizer.decode(tokens[0, inputs.input_ids.shape[1]:], skip_special_tokens=True).strip()

    benchmark(generate, test_data, "official_baseline.json")
