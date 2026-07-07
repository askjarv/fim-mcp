from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


def _bool_from_env(value: str | None, default: bool) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


@dataclass(frozen=True)
class TripwireConfig:
    host: str
    username: str
    api_token: str
    verify_ssl: bool = True
    timeout: float = 30.0

    @property
    def api_base_url(self) -> str:
        base = self.host.rstrip("/")
        if base.endswith("/api/v1"):
            return base
        if base.endswith("/api"):
            return f"{base}/v1"
        return f"{base}/api/v1"


def load_config() -> TripwireConfig:
    load_dotenv()

    host = os.getenv("TE_HOST", "").strip()
    username = os.getenv("TE_USERNAME", "").strip()
    api_token = os.getenv("TE_API_TOKEN", "").strip()

    missing = [
        name
        for name, value in {
            "TE_HOST": host,
            "TE_USERNAME": username,
            "TE_API_TOKEN": api_token,
        }.items()
        if not value
    ]
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")

    return TripwireConfig(
        host=host,
        username=username,
        api_token=api_token,
        verify_ssl=_bool_from_env(os.getenv("TE_VERIFY_SSL"), True),
        timeout=float(os.getenv("TE_TIMEOUT", "30")),
    )
