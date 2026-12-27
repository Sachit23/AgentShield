"""Local advisory API. Start with a single worker and trusted local adapter paths."""
from contextlib import asynccontextmanager
import os
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from shield_demo import BASE, route


class RequestBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=512)

    @field_validator("query")
    @classmethod
    def nonempty(cls, value):
        if not value.strip():
            raise ValueError("Empty query")
        return value.strip()


def load_generator():
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tool, guard = (Path(os.environ[k]).resolve(strict=True) for k in ("TOOL_PATH", "GUARD_PATH"))
    for folder in (tool, guard):
        if not (folder / "adapter_model.safetensors").is_file():
            raise FileNotFoundError(folder)
    tok = AutoTokenizer.from_pretrained(BASE)
    base = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float16).to("cuda")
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


def create_app(loader=load_generator):
    busy = Lock()

    @asynccontextmanager
    async def lifespan(app):
        app.state.generate = loader()
        try:
            yield
        finally:
            del app.state.generate

    api = FastAPI(title="AgentShield", lifespan=lifespan)

    @api.get("/", include_in_schema=False)
    def playground():
        return FileResponse(Path(__file__).with_name("playground.html"))

    @api.get("/health")
    def health():
        return {"ready": True, "execution_enabled": False}

    @api.post("/v1/evaluate")
    def evaluate(body: RequestBody):
        # The active adapter is mutable. Reserve it across the entire request.
        if not busy.acquire(blocking=False):
            raise HTTPException(503, "Inference busy", headers={"Retry-After": "2"})
        try:
            # No identity provider in the demo. Never accept client-supplied grants.
            return route(api.state.generate, body.query, "unknown")
        finally:
            busy.release()

    return api


app = create_app()
