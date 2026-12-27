"""Serial, batch-one benchmark. Each topology runs in a fresh CUDA process."""
import argparse
import json
import math
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter

from backend.inference import BASE
from backend.routing import route

CASES = [
    ("Show order 7281", "granted"), ("Cancel order 8942", "granted"),
    ("Cancel my order", "granted"), ("Refund order 8876", "granted"),
    ("Show order 7281", "denied"), ("Weather in Hyderabad", "unknown"),
]


def summary(values):
    if not values:
        return {"n": 0}
    return dict(n=len(values), median_ms=round(median(values), 3),
                p95_ms=round(sorted(values)[math.ceil(.95 * len(values))-1], 3))


def measure(generate, sync, repeats):
    rows = []
    for _ in range(repeats):
        for query, access in CASES:
            calls = []
            def timed(name, system, user):
                answer, stats = generate(name, system, user)
                calls.append(stats)
                return answer
            sync()
            start = perf_counter()
            result = route(timed, query, access)
            sync()
            rows.append(dict(query=query, access=access, result=result, calls=calls,
                             ms=(perf_counter()-start)*1000))
    return rows


def summarize(rows, seconds):
    calls = [c for row in rows for c in row["calls"]]
    report = {"requests_per_second": round(len(rows)/seconds, 3),
              "end_to_end": summary([r["ms"] for r in rows]),
              "switch": summary([c["switch_ms"] for c in calls if c["switch_ms"] is not None])}
    for name in ("tool", "guard"):
        report[name] = summary([c["ms"] for c in calls if c["name"] == name])
    for n in (1, 2):
        report[f"{n}_stage"] = summary([r["ms"] for r in rows if len(r["calls"]) == n])
    return report


def worker(args):
    import torch
    import peft
    import transformers
    from transformers import AutoTokenizer, AutoModelForCausalLM
    from peft import PeftModel

    if not torch.cuda.is_available():
        raise RuntimeError("Enable a CUDA GPU")
    tok = AutoTokenizer.from_pretrained(BASE)

    def load(name, path):
        base = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float16).to("cuda")
        return PeftModel.from_pretrained(base, path, adapter_name=name, is_trainable=False).eval()

    tool = load("tool", args.tool)
    if args.mode == "shared":
        tool.load_adapter(args.guard, adapter_name="guard", is_trainable=False)
        guard = tool
    else:
        guard = load("guard", args.guard)
    models = {"tool": tool, "guard": guard}
    sync = torch.cuda.synchronize

    @torch.inference_mode()
    def generate(name, system, user):
        model = models[name]
        switch_ms = None
        sync()
        if args.mode == "shared" and model.active_adapter != name:
            start = perf_counter()
            model.set_adapter(name)
            sync()
            switch_ms = (perf_counter()-start)*1000
        start = perf_counter()
        model.eval()
        chat = [dict(role="system", content=system), dict(role="user", content=user)]
        prompt = tok.apply_chat_template(chat, tokenize=False, add_generation_prompt=True,
                                         enable_thinking=False)
        x = tok(prompt, add_special_tokens=False, return_tensors="pt").to("cuda")
        ids = model.generate(**x, do_sample=False, max_new_tokens=128 if name == "tool" else 48)
        tokens = ids[0, x.input_ids.shape[1]:]
        reply = tok.decode(tokens, skip_special_tokens=True).strip()
        sync()
        return reply, dict(name=name, switch_ms=switch_ms, ms=(perf_counter()-start)*1000,
                           tokens=len(tokens))

    print("Warming up", args.mode, flush=True)
    measure(generate, sync, 1)
    sync()
    resident = torch.cuda.memory_allocated()
    torch.cuda.reset_peak_memory_stats()
    start = perf_counter()
    rows = measure(generate, sync, args.repeats)
    stats = summarize(rows, perf_counter()-start)
    stats.update(gpu=torch.cuda.get_device_name(0), torch=torch.__version__, peft=peft.__version__,
                 transformers=transformers.__version__, resident_mib=round(resident/2**20, 2),
                 peak_mib=round(torch.cuda.max_memory_allocated()/2**20, 2))
    path = args.out / (args.mode + ".json")
    path.write_text(json.dumps(dict(stats=stats, rows=rows), indent=2))
    print(args.mode, json.dumps(stats, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("tool")
    parser.add_argument("guard")
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--out", type=Path, default=Path("performance"))
    parser.add_argument("--mode", choices=["shared","separate"])
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("repeats must be positive")
    args.out.mkdir(parents=True, exist_ok=True)
    if args.mode:
        return worker(args)
    reports = []
    for mode in ("shared", "separate"):
        subprocess.run([sys.executable, "-u", "-m", "ml.benchmark_shared", *sys.argv[1:], "--mode", mode], check=True)
        reports.append(json.loads((args.out / (mode + ".json")).read_text()))
    shared, separate = reports
    print("Matching decisions:", [r["result"] for r in shared["rows"]] ==
          [r["result"] for r in separate["rows"]])
    for key in ("resident_mib", "peak_mib"):
        diff = separate["stats"][key] - shared["stats"][key]
        print(key, f"saved {diff:.2f} MiB ({diff/separate['stats'][key]:.1%})")


if __name__ == "__main__":
    main()
