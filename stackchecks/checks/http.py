from __future__ import annotations

import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from .. import __version__
from ..errors import DEFAULT_TIMEOUT, fail, get_int, get_number, get_str, required_keys
from ..models import checkResult
from . import display_target, register

ALLOWED_KEYS = frozenset({"url", "expected_status", "timeout"})

DEFAULTS: dict[str, Any]= {"expected_status": 200}
_USER_AGENT = f"stackcheck/{__version__}"

def validate(cfg: dict[str, Any], ctx: str) -> None:
    required_keys(cfg, required=("url",), allowed=ALLOWED_KEYS | {"type"}, ctx=ctx)

    url = get_str(cfg, "url", ctx)
    if url is not None:
        #scheme is the part that stores 'http', 'https'
        scheme = urllib.parse.urlsplit(url).scheme.lower()
        if scheme not in {"http", "https"}:
            fail(f"{ctx}: 'url' must start with http:// or https:// (got {url!r})")
    get_int(cfg, "expected_status", ctx, lo=100, hi=599)
    get_number(cfg, "timeout", ctx, positive=True)


@register("http")
def check(cfg: dict[str, Any]) -> checkResult:
    url = str(cfg["url"])
    expected = int(cfg.get("expected_status", 200))
    timeout = float(cfg.get("timeout") or DEFAULT_TIMEOUT)
    request = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = int(response.status)
    except urllib.error.HTTPError as exc:
        status = int(exc.code)  # any HTTP status counts as a response
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return checkResult(
            "http",
            display_target(cfg),
            ok=False,
            details="unreachable",
            error=f"{type(reason).__name__}: {reason}",
        )
    ok = status == expected
    return checkResult(
        "http",
        display_target(cfg),
        ok=ok,
        details=str(status),
        error=None if ok else f"expected HTTP {expected}, got HTTP {status}",
    )
