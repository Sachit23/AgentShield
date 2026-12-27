"""Offline, serial AgentShield demo. Model labels never authorize actions."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from backend.inference import BASE, load_generator
from backend.routing import route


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


def demo(tool, guard):
    generate = load_generator(tool, guard)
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
