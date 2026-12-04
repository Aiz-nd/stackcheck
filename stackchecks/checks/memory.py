from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from ..errors import get_number, get_percent, required_keys
from ..models import checkResult
from . import register

ALLOWED_KEYS = frozenset({"threshold", "timeout"})
DEFAULTS: dict[str, Any] = {"threshold": 90}
MEMORY_INFO_PATH = Path("/proc/meminfo")

def parse_meminfo(text: str) -> dict[str, float]:
  data: dict[str, float] = {}
  for line in text.splitlines():
    key, _, rest = line.partition(":")
    fields = rest.split()
    if not fields:
      continue  # blank or malformed line
    try:
      data[key.strip()] = float(fields[0])
    except ValueError:
      continue
  return data


def _proc_percent(path: Path = MEMORY_INFO_PATH) -> float:
    info = parse_meminfo(path.read_text(encoding="utf-8"))
    total = info.get("MemTotal", 0.0)
    available = info.get("MemAvailable", info.get("MemFree", 0.0))
    if total <= 0:
      raise RuntimeError("MemTotal missing or zero in /proc/meminfo")
    return (total - available) / total * 100


def _windows_percent() -> float:
  import ctypes

  class _MemoryStatusEx(ctypes.Structure):
      """ctypes mirror of the win32 MEMORYSTATUSEX struct."""
      _fields_ = [
        ("dwLength", ctypes.c_uint32),
        ("dwMemoryLoad", ctypes.c_uint32),
        ("ullTotalPhys", ctypes.c_uint64),
        ("ullAvailPhys", ctypes.c_uint64),
        ("ullTotalPageFile", ctypes.c_uint64),
        ("ullAvailPageFile", ctypes.c_uint64),
        ("ullTotalVirtual", ctypes.c_uint64),
        ("ullAvailVirtual", ctypes.c_uint64),
        ("ullAvailExtendedVirtual", ctypes.c_uint64),
        ]

  status = _MemoryStatusEx()
  status.dwLength = ctypes.sizeof(_MemoryStatusEx)
  if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
    raise RuntimeError("GlobalMemoryStatusEx call failed")
  return float(status.dwMemoryLoad)


def _memory_percent() -> float:
    try:
      import psutil  # optional dependency: pip install .[memory]
    except ImportError:
      pass
    else:
      return float(psutil.virtual_memory().percent)
    if sys.platform == "win32":
      return _windows_percent()
    return _proc_percent()

def validate(cfg: dict[str, Any], ctx: str) -> None:
    """Validate a ``memory`` entry; raise ConfigError with a helpful message."""
    required_keys(cfg, required=(), allowed=ALLOWED_KEYS | {"type"}, ctx=ctx)
    get_percent(cfg, "threshold", ctx)
    get_number(cfg, "timeout", ctx, positive=True)


@register("memory")
def check(cfg: dict[str, Any]) -> checkResult:
  threshold = float(cfg.get("threshold", 90))
  try:
    percent = _memory_percent()
  except (ImportError, OSError, RuntimeError) as exc:
    return checkResult(
      "memory",
      "system",
      ok=False,
      details="unavailable",
      error=f"cannot read memory usage ({exc})",
    )
  ok = percent <= threshold
  return checkResult(
    "memory",
    "system",
    ok=ok,
    details=f"{percent:.0f}%",
    error=None if ok else f"memory usage {percent:.0f}% exceeds threshold {threshold:.0f}%",
  )
