from __future__ import annotations
import shutil
from pathlib import Path
from typing import Any

from ..errors import get_number, get_percent, get_str, required_keys
from ..models import checkResult
from . import register

ALLOWED_KEYS = frozenset({"path", "threshold", "timeout"})
DEFAULTS: dict[str, Any] = {"threshold": 90}

def validation(cfg: dict[str, Any], ctx: str)->None:
  required_keys(cfg, required=("path",), allowed=ALLOWED_KEYS | {"type"}, ctx=ctx)
  get_str(cfg, "path", ctx)
  get_percent(cfg, "threshold", ctx)
  get_number(cfg, "timeout", ctx, positive=True)


@register("disk")
def check(cfg: dict[str, Any]) -> checkResult:
  path = str(cfg["path"])
  root = Path(path)
  if not root.exists():
    return checkResult( "disk", path, ok=False, details="missing", error=f"path does not exist: {path}")
  usage = shutil.disk_usage(root)
  if usage.total <= 0:
    return checkResult("disk", path, ok=False, details="error", error="filesystem reports zero total size"
    )

  percent =usage.used / usage.total * 100
  threshold= float(cfg.get("threshold", 90))
  ok= percent <= threshold
  return checkResult(
    "disk",
    path,
    ok=ok,
    details=f"{percent:.0f}%",
    error=None if ok else f"disk usage {percent:.0f}% exceeds threshold {threshold:.0f}%",
  )
