"""In Colab run %run -m ml.baseline first, then use fit(model, tokenizer, train_data, validation_data)."""
import torch
from peft import LoraConfig, TaskType, get_peft_model
from torch.nn.utils.rnn import pad_sequence
from torch.utils.data import DataLoader
from ml.baseline import benchmark
from ml.prepare import PROMPT


def encode(tokenizer, messages):
    prompt = tokenizer.apply_chat_template(messages, tokenize=False,
        add_generation_prompt=True, enable_thinking=False)
    return tokenizer.encode(prompt, add_special_tokens=False)


def fit(model, tokenizer, train_data, validation_data):
    if getattr(model, "peft_config", None):
        raise ValueError("Adapter already present. Reload the clean base model first.")
    torch.manual_seed(42)
    samples = []
    for row in train_data:
        messages = row["messages"]
        prefix = encode(tokenizer, messages[:2])
        answer = tokenizer.encode(messages[2]["content"], add_special_tokens=False)
        answer.append(tokenizer.eos_token_id)
        samples.append((torch.tensor(prefix + answer),
                        torch.tensor([-100] * len(prefix) + answer)))

    def collate(rows):
        ids, labels = zip(*rows)
        y = pad_sequence(labels, batch_first=True, padding_value=-100)
        x = pad_sequence(ids, batch_first=True, padding_value=tokenizer.eos_token_id)
        mask = torch.arange(x.size(1))[None, :] < torch.tensor([len(i) for i in ids])[:, None]
        return dict(input_ids=x.cuda(), attention_mask=mask.long().cuda(), labels=y.cuda())

    loader = DataLoader(samples, batch_size=2, shuffle=True, collate_fn=collate)
    config = LoraConfig(r=8, lora_alpha=16, lora_dropout=0.05, bias="none",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj"], task_type=TaskType.CAUSAL_LM)
    adapter = get_peft_model(model, config)
    adapter.print_trainable_parameters()
    params = [p for p in adapter.parameters() if p.requires_grad]
    assert all(p.dtype == torch.float32 for p in params)
    optimizer = torch.optim.AdamW(params, lr=1e-4)
    scaler = torch.amp.GradScaler("cuda")
    adapter.train()
    optimizer.zero_grad(set_to_none=True)
    losses = []
    for i, batch in enumerate(loader):
        group = min(4, len(loader) - (i // 4) * 4)
        with torch.autocast("cuda", dtype=torch.float16):
            loss = adapter(**batch, use_cache=False).loss
        if not torch.isfinite(loss):
            raise FloatingPointError("Non-finite training loss")
        losses.append(loss.item())
        scaler.scale(loss / group).backward()
        if (i + 1) % 4 == 0 or i + 1 == len(loader):
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(params, 1.0)
            scaler.step(optimizer)
            scaler.update()
            optimizer.zero_grad(set_to_none=True)
        if (i + 1) % 25 == 0:
            print(f"Batch {i+1}/{len(loader)} | mean loss {sum(losses[-25:])/25:.4f}")

    adapter.eval()
    adapter.save_pretrained("agenttool_lora")
    tokenizer.save_pretrained("agenttool_lora")

    @torch.inference_mode()
    def predict(query):
        prefix = encode(tokenizer, [{"role":"system","content":PROMPT},
                                    {"role":"user","content":query}])
        ids = torch.tensor([prefix], device="cuda")
        out = adapter.generate(input_ids=ids, attention_mask=torch.ones_like(ids),
                               max_new_tokens=128, do_sample=False)
        return tokenizer.decode(out[0, len(prefix):], skip_special_tokens=True).strip()

    benchmark(predict, validation_data, "validation_results.json")
    return adapter, predict
