"""Same-origin web application with a single inference slot per process."""
from contextlib import asynccontextmanager
from pathlib import Path
import os

from backend.desk import desk_router, initialize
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


def create_app(loader=None, *, mode="live", database=None, device="cuda"):
    if mode not in {"demo", "live"}:
        raise ValueError("Choose demo or live")
    path = database or os.environ.get("AGENTSHIELD_DB", "var/support.sqlite3")
    busy = Lock()

    @asynccontextmanager
    async def lifespan(app):
        initialize(path)
        if loader is not None:
            app.state.generate = loader()
        elif mode == "demo":
            app.state.generate = demo.generate
        else:
            app.state.generate = load_generator(device=device)
        try:
            yield
        finally:
            del app.state.generate

    api = FastAPI(title="AgentShield", version="1.0", lifespan=lifespan,
                  description="Local support sandbox. Only explicit approval cancels a sample order.")
    api.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @api.get("/", include_in_schema=False)
    def desk():
        return page("desk.html")

    @api.get("/playground", include_in_schema=False)
    def playground():
        return page("index.html")

    def page(name):
        return FileResponse(WEB / name, headers={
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
        return infer(body.query, "unknown")

    def infer(query, access):
        if not busy.acquire(blocking=False):
            raise HTTPException(503, "Inference busy", headers={"Retry-After": "2"})
        try:
            result = route(api.state.generate, query, access)
            if result["reason"] in {"invalid envelope", "invalid types", "invalid arguments"} or not isinstance(result.get("proposal"), dict):
                result.pop("proposal", None)
            return result
        finally:
            busy.release()

    api.include_router(desk_router(path, infer, mode))
    return api
