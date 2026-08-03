"""Local runtime configuration for TunaSwarm."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from lib.local_llm import LocalLLMClient


def _integer_env(name: str, default: int, *, minimum: int, maximum: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        value = default
    return min(max(value, minimum), maximum)


@dataclass(frozen=True)
class RuntimeConfig:
    root: Path
    data_dir: Path
    host: str = "127.0.0.1"
    port: int = 4123
    max_body_bytes: int = 1_048_576
    allowed_origins: tuple[str, ...] = ("http://127.0.0.1:3000", "http://localhost:3000")
    local_llm: LocalLLMClient = field(default_factory=lambda: LocalLLMClient(endpoint=""))

    @classmethod
    def from_env(cls, root: Path | None = None) -> "RuntimeConfig":
        resolved_root = (root or Path(__file__).resolve().parents[1]).resolve()
        raw_data_dir = os.getenv("TUNASWARM_DATA_DIR", "data")
        data_dir = Path(raw_data_dir)
        if not data_dir.is_absolute():
            data_dir = resolved_root / data_dir

        requested_host = os.getenv("API_HOST", os.getenv("TUNASWARM_API_HOST", "127.0.0.1"))
        allow_remote = os.getenv("TUNASWARM_ALLOW_REMOTE", "false").lower() == "true"
        host = requested_host if requested_host in {"127.0.0.1", "localhost", "::1"} or allow_remote else "127.0.0.1"
        origins = tuple(item.strip() for item in os.getenv("ALLOWED_ORIGINS", ",".join(cls.allowed_origins)).split(",") if item.strip()) or cls.allowed_origins
        return cls(
            root=resolved_root,
            data_dir=data_dir.resolve(),
            host=host,
            port=_integer_env("API_PORT", 4123, minimum=0, maximum=65535),
            max_body_bytes=_integer_env("TUNASWARM_MAX_BODY_BYTES", 1_048_576, minimum=1024, maximum=10_485_760),
            allowed_origins=origins,
            local_llm=LocalLLMClient(
                endpoint=os.getenv("LOCAL_LLM_BASE_URL", ""),
                model=os.getenv("LOCAL_LLM_MODEL", "gpt-oss-20b"),
                api_key=os.getenv("LOCAL_LLM_API_KEY", ""),
                timeout=_integer_env("LOCAL_LLM_TIMEOUT", 30, minimum=1, maximum=300),
            ),
        )
