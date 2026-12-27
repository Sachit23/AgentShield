"""Train an independent Qwen3 guard adapter. No actions or tools are executed."""
import argparse
import json
from pathlib import Path
from ml.guard_data import build
from ml.guard_baseline import evaluate
from ml.score_guard import report


def encode_example(tokenizer, row):
    system, user, target = row["messages"]
    prompt = tokenizer.apply_chat_template([system, user], tokenize=False,
                                           add_generation_prompt=True, enable_thinking=False)
    context = tokenizer.encode(prompt, add_special_tokens=False)
    answer = tokenizer.encode(target["content"], add_special_tokens=False)
    answer.append(tokenizer.eos_token_id)
    return context + answer, [-100] * len(context) + answer


def main(out):
    import torch
    from torch.nn.utils.rnn import pad_sequence
    from torch.utils.data import DataLoader
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from peft import LoraConfig, TaskType, get_peft_model

    if not torch.cuda.is_available():
        raise RuntimeError("Select a GPU runtime in Colab")
    if out.exists():
        raise FileExistsError(f"{out} exists. Choose another --out to preserve the run.")
    torch.manual_seed(42)
    name = "Qwen/Qwen3-0.6B"
    tok = AutoTokenizer.from_pretrained(name)
    base = AutoModelForCausalLM.from_pretrained(name, dtype=torch.float16).to("cuda")
    config = LoraConfig(r=8, lora_alpha=16, lora_dropout=0.05, bias="none",
                        task_type=TaskType.CAUSAL_LM,
                        target_modules=["q_proj", "k_proj", "v_proj", "o_proj"])
    model = get_peft_model(base, config)
    model.print_trainable_parameters()
    params = [p for p in model.parameters() if p.requires_grad]
    if not params or any(p.dtype != torch.float32 for p in params):
        raise RuntimeError("Expected FP32 adapter weights for mixed precision")
    data = [encode_example(tok, r) for r in build("train")]

    def collate(batch):
        ids, labels = zip(*batch)
        x = pad_sequence([torch.tensor(i) for i in ids], batch_first=True,
                         padding_value=tok.eos_token_id)
        y = pad_sequence([torch.tensor(i) for i in labels], batch_first=True, padding_value=-100)
        mask = torch.arange(x.size(1))[None, :] < torch.tensor(list(map(len, ids)))[:, None]
        return dict(input_ids=x.cuda(), labels=y.cuda(), attention_mask=mask.long().cuda())

    batches = DataLoader(data, batch_size=2, shuffle=True, collate_fn=collate)
    optim = torch.optim.AdamW(params, lr=1e-4)
    scaler = torch.amp.GradScaler("cuda")
    model.train()
    optim.zero_grad(set_to_none=True)
    losses = []
    for i, batch in enumerate(batches):
        group_size = min(4, len(batches) - (i // 4) * 4)
        with torch.autocast("cuda", dtype=torch.float16):
            loss = model(**batch, use_cache=False).loss
        if not torch.isfinite(loss):
            raise FloatingPointError("Training loss is not finite")
        losses.append(loss.item())
        scaler.scale(loss / group_size).backward()
        if (i + 1) % 4 == 0 or i + 1 == len(batches):
            scaler.unscale_(optim)
            torch.nn.utils.clip_grad_norm_(params, 1.0)
            scaler.step(optim)
            scaler.update()
            optim.zero_grad(set_to_none=True)
        if (i + 1) % 25 == 0:
            print(f"Batch {i+1}/{len(batches)} | mean loss {sum(losses[-25:])/25:.4f}", flush=True)

    out.mkdir(parents=True)
    model.eval()
    model.save_pretrained(out / "adapter")
    tok.save_pretrained(out / "adapter")
    (out / "losses.json").write_text(json.dumps(losses), encoding="utf8")

    @torch.inference_mode()
    def predict(messages):
        prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True,
                                         enable_thinking=False)
        inputs = tok(prompt, return_tensors="pt", add_special_tokens=False).to(model.device)
        tokens = model.generate(**inputs, max_new_tokens=48, do_sample=False)
        return tok.decode(tokens[0, inputs.input_ids.shape[1]:], skip_special_tokens=True).strip()

    rows = evaluate(predict, split="validation", output=out / "validation.json")
    print("Decision metrics after removing outer Markdown fences")
    report(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("guard_v1"))
    main(parser.parse_args().out)
