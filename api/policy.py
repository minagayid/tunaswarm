"""Validation rules for the loopback API."""

from __future__ import annotations

import json
import math
from typing import Any, Dict


def _bounded_int(value: Any, name: str, *, minimum: int, maximum: int) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be an integer")
    try:
        result = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if result < minimum or result > maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return result


def validate_run_payload(body: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(body, dict):
        raise ValueError("request body must be a JSON object")
    run_id = str(body.get("run_id") or "").strip()
    if not run_id or len(run_id) > 120:
        raise ValueError("run_id is required and must be at most 120 characters")
    if any(ch in run_id for ch in ("/", "\\", "\x00")):
        raise ValueError("run_id contains an unsafe character")
    total_steps = _bounded_int(body.get("total_steps", 5), "total_steps", minimum=1, maximum=100)
    metadata = body.get("metadata") or {}
    if not isinstance(metadata, dict):
        raise ValueError("metadata must be a JSON object")
    try:
        json.dumps(metadata)
    except (TypeError, ValueError) as exc:
        raise ValueError("metadata must be JSON serializable") from exc
    return {"run_id": run_id, "total_steps": total_steps, "metadata": metadata}


def validate_token_usage(body: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(body, dict):
        raise ValueError("request body must be a JSON object")
    agent_id = str(body.get("agent_id") or "").strip()
    if not agent_id or len(agent_id) > 120:
        raise ValueError("agent_id is required and must be at most 120 characters")
    run_id = str(body.get("run_id") or "run-local").strip()
    prompt_tokens = _bounded_int(body.get("prompt_tokens", 0), "prompt_tokens", minimum=0, maximum=10_000_000)
    completion_tokens = _bounded_int(body.get("completion_tokens", 0), "completion_tokens", minimum=0, maximum=10_000_000)
    try:
        cost = float(body.get("est_cost_usd", 0.0))
    except (TypeError, ValueError) as exc:
        raise ValueError("est_cost_usd must be a number") from exc
    if not math.isfinite(cost) or cost < 0 or cost > 1_000_000:
        raise ValueError("est_cost_usd must be finite and between 0 and 1000000")
    model = str(body.get("model") or "offline").strip()[:200]
    return {
        "run_id": run_id,
        "agent_id": agent_id,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
        "est_cost_usd": cost,
        "model": model,
    }
