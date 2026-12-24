import time
from typing import Any, Type

from ollama import Client
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.models import AgentRun


class OllamaWrapper:
    def __init__(self, host: str | None = None):
        self.host = host or settings.OLLAMA_BASE_URL
        self._client: Client | None = None

    @property
    def client(self) -> Client:
        if self._client is None:
            self._client = Client(host=self.host)
        return self._client

    def list_models(self) -> list[str]:
        resp = self.client.list()
        models = getattr(resp, "models", None) or (
            resp.get("models", []) if isinstance(resp, dict) else []
        )
        names: list[str] = []
        for m in models:
            name = getattr(m, "model", None) or (
                m.get("model") or m.get("name") if isinstance(m, dict) else str(m)
            )
            if name:
                names.append(name)
        return names

    def chat_structured(
        self,
        messages: list[dict[str, str]],
        schema: Type[BaseModel],
        model: str | None = None,
        num_ctx: int | None = None,
        temperature: float = 0.0,
    ) -> tuple[str, dict[str, int]]:
        kwargs: dict[str, Any] = {
            "model": model or settings.LLM_MODEL,
            "messages": messages,
            "format": schema.model_json_schema(),
            "options": {
                "temperature": temperature,
                "num_ctx": num_ctx or settings.OLLAMA_NUM_CTX,
            },
            "keep_alive": settings.OLLAMA_KEEP_ALIVE,
        }
        if settings.OLLAMA_DISABLE_THINK:
            kwargs["think"] = False

        t0 = time.perf_counter()
        resp = self.client.chat(**kwargs)
        wall_ms = int((time.perf_counter() - t0) * 1000)

        content = resp.message.content if hasattr(resp, "message") else resp["message"]["content"]
        total_ns = getattr(resp, "total_duration", None) or 0
        usage = {
            "prompt_tokens": int(getattr(resp, "prompt_eval_count", None) or 0),
            "eval_tokens": int(getattr(resp, "eval_count", None) or 0),
            "duration_ms": int(total_ns // 1_000_000) if total_ns else wall_ms,
        }
        return content, usage

    def embed(
        self,
        texts: list[str],
        model: str | None = None,
        num_ctx: int | None = None,
    ) -> tuple[list[list[float]], dict[str, int]]:
        t0 = time.perf_counter()
        resp = self.client.embed(
            model=model or settings.EMBED_MODEL,
            input=texts,
            options={"num_ctx": num_ctx or settings.OLLAMA_EMBED_NUM_CTX},
            keep_alive=settings.OLLAMA_KEEP_ALIVE,
        )
        wall_ms = int((time.perf_counter() - t0) * 1000)

        embeddings = getattr(resp, "embeddings", None) or resp["embeddings"]
        total_ns = getattr(resp, "total_duration", None) or 0
        usage = {
            "prompt_tokens": int(getattr(resp, "prompt_eval_count", None) or 0),
            "eval_tokens": 0,
            "duration_ms": int(total_ns // 1_000_000) if total_ns else wall_ms,
        }
        return embeddings, usage


def log_agent_run(
    db: Session,
    *,
    agent_name: str,
    action: str,
    status: str,
    job_id: str | None = None,
    model_name: str | None = None,
    prompt_tokens: int = 0,
    eval_tokens: int = 0,
    duration_ms: int = 0,
    error_message: str | None = None,
    meta: dict[str, Any] | None = None,
) -> AgentRun:
    row = AgentRun(
        job_id=job_id,
        agent_name=agent_name,
        action=action,
        model_name=model_name,
        status=status,
        prompt_tokens=prompt_tokens,
        eval_tokens=eval_tokens,
        duration_ms=duration_ms,
        error_message=error_message,
        meta=meta or {},
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


ollama_client = OllamaWrapper()
