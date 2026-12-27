"""Same-origin web application with a single inference slot per process."""
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend import demo
from backend.inference import load_generator
from backend.routing import route

WEB = Path(__file__).resolve().parents[1] / "frontend"


class RequestBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=512)

    @field_validator("query")
    @classmethod
    def nonempty(cls, value):
        if not value.strip():
            raise ValueError("Empty query")
        return value.strip()


class Decision(BaseModel):
    status: Literal["STOP", "BLOCK", "REVIEW"]
    reason: str
    proposal: dict | None = None
    advisory: Literal["ALLOW", "BLOCK", "REVIEW", "INVALID"] | None = None


def create_app(loader=None, *, mode="live"):
    if mode not in {"demo", "live"}:
        raise ValueError("Choose demo or live")
    busy = Lock()

    @asynccontextmanager
    async def lifespan(app):
        if loader is not None:
            app.state.generate = loader()
        elif mode == "demo":
            app.state.generate = demo.generate
        else:
            app.state.generate = load_generator()
        try:
            yield
        finally:
            del app.state.generate

    api = FastAPI(title="AgentShield", version="1.0", lifespan=lifespan,
                  description="Advisory decisions only. No tool calls are executed.")
    api.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @api.get("/", include_in_schema=False)
    def playground():
        return FileResponse(WEB / "index.html", headers={
            "Cache-Control": "no-cache",
            "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
        })

    @api.get("/health")
    def health():
        return {"ready": True, "execution_enabled": False, "mode": mode}

    @api.post("/v1/evaluate", response_model=Decision, response_model_exclude_none=True,
              responses={503: {"description": "Model busy. See Retry-After."}})
    def evaluate(body: RequestBody):
        """Evaluate one proposal. The client cannot grant itself access."""
        if not busy.acquire(blocking=False):
            raise HTTPException(503, "Inference busy", headers={"Retry-After": "2"})
        try:
            result = route(api.state.generate, body.query, "unknown")
            if result["reason"] in {"invalid envelope", "invalid types", "invalid arguments"} or not isinstance(result.get("proposal"), dict):
                result.pop("proposal", None)
            return result
        finally:
            busy.release()

    return api
