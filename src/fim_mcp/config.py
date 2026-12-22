from __future__ import annotations

import os
import re
from dataclasses import dataclass

from dotenv import load_dotenv


class MissingSettingsError(RuntimeError):
    """Required environment variable names are safe to include in reports."""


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


def console_settings() -> tuple[list[str], str | None]:
    """Return configured aliases and the implicit target, if any."""
    load_dotenv()
    value = os.getenv("TE_CONSOLES")
    if value is None:
        return ["default"], "default"

    names = [name.strip().lower() for name in value.split(",")]
    if any(not re.fullmatch(r"[a-z0-9_]+", name) for name in names):
        raise ValueError("TE_CONSOLES requires comma-separated names using letters, digits or underscores")
    if "all" in names:
        raise ValueError("The console name 'all' is reserved for reporting")
    if len(names) != len(set(names)):
        raise ValueError("Duplicate name in TE_CONSOLES")

    default = os.getenv("TE_DEFAULT_CONSOLE", "").strip().lower() or None
    if default and default not in names:
        raise ValueError("TE_DEFAULT_CONSOLE must name a console in TE_CONSOLES")
    return names, names[0] if len(names) == 1 else default


def load_config(console: str | None = None) -> TripwireConfig:
    names, default = console_settings()
    target = default if console is None else console.strip().lower()
    if target not in names:
        raise ValueError(f"Select a console from: {', '.join(names)}")

    prefix = "TE_" if "TE_CONSOLES" not in os.environ else f"TE_{target.upper()}_"
    required = ["HOST", "USERNAME", "API_TOKEN"]
    settings = {key: os.getenv(prefix + key, "").strip() for key in required}
    missing = [prefix + key for key, value in settings.items() if not value]
    if missing:
        raise MissingSettingsError(f"Missing required environment variables: {', '.join(missing)}")

    return TripwireConfig(
        host=settings["HOST"],
        username=settings["USERNAME"],
        api_token=settings["API_TOKEN"],
        verify_ssl=_bool_from_env(os.getenv(prefix + "VERIFY_SSL"), True),
        timeout=float(os.getenv(prefix + "TIMEOUT", "30")),
    )
