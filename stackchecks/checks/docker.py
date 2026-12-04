from __future__ import annotations

import shutil
import subprocess
from typing import Any

from ..errors import DEFAULT_TIMEOUT, fail, get_number, get_str, required_keys
from ..models import checkResult
from . import register

ALLOWED_KEYS = frozenset({"container", "expected_status", "timeout"})
DEFAULTS: dict[str, Any] = {"expected_status": "running"}

_KNOWN_STATUS= frozenset({"created", "running", "paused", "restarting", "removing", "exited", "dead"})

def validation(cfg: dict[str, Any], ctx: str)-> None:
  required_keys(cfg, required=("container",), allowed=ALLOWED_KEYS | {"type"}, ctx=ctx)
  get_str(cfg, "container", ctx)
  expected = get_str(cfg, "expected_status", ctx)
  if expected is not None and expected not in _KNOWN_STATUS:
    known = ", ".join(sorted(_KNOWN_STATUS))
    fail(f"{ctx}: 'expected_status' must be one of {known} (got {expected!r})")
  get_number(cfg, "timeout", ctx, positive=True)


@register("docker")
def check(cfg: dict[str, Any]) -> checkResult:
  name = str(cfg["container"])
  expected = str(cfg.get("expected_status", "running"))
  docker_bin = shutil.which("docker")
  if docker_bin is None:
    return checkResult(
      "docker",
      name,
      ok=False,
      details="unavailable",
      error="docker CLI not found in PATH (is Docker installed?)",
      )

  try:
      proc = subprocess.run(
        [docker_bin, "inspect", "--format", "{{.State.Status}}", name],
        capture_output=True,
        text=True,
        timeout=float(cfg.get("timeout") or DEFAULT_TIMEOUT),
      )
  except subprocess.TimeoutExpired:
        waited = cfg.get("timeout") or DEFAULT_TIMEOUT
        return checkResult(
          "docker",
          name,
          ok=False,
          details="timeout",
          error=f"docker inspect did not answer within {waited:g}s",
        )
  except OSError as err:
        return checkResult("docker", name, ok=False, details="error", error=str(err))
  if proc.returncode != 0:
        lines = (proc.stderr or "").strip().splitlines()
        first = lines[0] if lines else f"docker inspect exited with code {proc.returncode}"
        details = "not found" if "no such object" in first.lower() else "error"
        return checkResult("docker", name, ok=False, details=details, error=first)
  
  status = proc.stdout.strip()
  ok = status == expected
  return checkResult(
    "docker",
    name,
    ok=ok,
    details=status,
    error=None if ok else f"container status is {status!r}, expected {expected!r}",
  )
  