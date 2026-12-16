from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, TypeVar

T = TypeVar("T")

# Approximate USD per 1M tokens for Groq Llama-3.1-8B-Instant telemetry tracking
DEFAULT_INPUT_COST_PER_1M = 0.05
DEFAULT_OUTPUT_COST_PER_1M = 0.08


def retry_with_backoff(
    func: Callable[[], T],
    max_retries: int = 3,
    base_delay: float = 0.5,
    retryable_exceptions: tuple[type[BaseException], ...] = (Exception,),
    sleep_fn: Callable[[float], None] = time.sleep,
) -> T:
    """Execute a callable with exponential backoff on transient API failures."""
    attempt = 0
    while True:
        try:
            return func()
        except retryable_exceptions:
            if attempt >= max_retries:
                raise
            delay = base_delay * (2 ** attempt)
            sleep_fn(delay)
            attempt += 1


def estimate_token_cost_usd(
    prompt_tokens: int,
    completion_tokens: int,
    input_rate_per_1m: float = DEFAULT_INPUT_COST_PER_1M,
    output_rate_per_1m: float = DEFAULT_OUTPUT_COST_PER_1M,
) -> float:
    cost = (prompt_tokens / 1_000_000.0) * input_rate_per_1m + (
        completion_tokens / 1_000_000.0
    ) * output_rate_per_1m
    return round(cost, 6)


class TelemetryLogger:
    """Append-only structured JSONL telemetry writer for LLM and web-search operations."""

    def __init__(self, log_path: str | Path = Path("logs") / "pipeline_telemetry.jsonl") -> None:
        self.log_path = Path(log_path)

    def log_event(
        self,
        *,
        stage: str,
        operation: str,
        status: str,
        latency_ms: float,
        model: str = "deterministic",
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        audit_id: str | None = None,
        metadata: dict | None = None,
    ) -> dict:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        total_tokens = prompt_tokens + completion_tokens
        record = {
            "audit_id": audit_id or f"AUD-{uuid.uuid4().hex[:10].upper()}",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "stage": stage,
            "operation": operation,
            "model": model,
            "status": status,
            "latency_ms": round(latency_ms, 2),
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "estimated_cost_usd": estimate_token_cost_usd(prompt_tokens, completion_tokens),
            "metadata": metadata or {},
        }
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record
