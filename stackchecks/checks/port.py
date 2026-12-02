from __future__ import annotations

import socket
from typing import Any

from ..errors import DEFAULT_TIMEOUT, get_int, get_number, get_str, required_keys
from ..models import checkResult
from . import register

ALLOWED_KEYS = frozenset({"host", "port", "timeout"})
DEFAULTS: dict[str, Any] = {}


def validate(cfg: dict[str, Any], ctx: str) -> None:
    required_keys(cfg, required=("host", "port"), allowed=ALLOWED_KEYS | {"type"}, ctx=ctx)
    get_str(cfg, "host", ctx)
    get_int(cfg, "port", ctx, lo=1, hi=65535)
    get_number(cfg, "timeout", ctx, positive=True)


@register("port")
def check(cfg: dict[str, Any]) -> checkResult:
    """Try to open a TCP connection"""
    host = str(cfg["host"])
    port = int(cfg["port"])
    target = f"{host}:{port}"
    timeout = float(cfg.get("timeout") or DEFAULT_TIMEOUT)
    try:
        with socket.create_connection((host, port), timeout=timeout):
            pass  # connected; close immediately
    except OSError as exc:  # refused, unreachable, timeout, DNS failure, ...
        return checkResult("port", target, ok=False, details="closed", error=str(exc))
    return checkResult("port", target, ok=True, details="open")
