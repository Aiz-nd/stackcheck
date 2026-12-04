from __future__  import annotations
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from .checks import run_check
from .errors import DEFAULT_TIMEOUT
from .models import checkResult

MAX_WORKERS= 32

def run_check(checks: list[dict[str, Any]], *, global_timeout: float |None= None, max_workers: int |None= None)-> list[checkResult]:
  resolved: list[dict[str, Any]] = []
  for entry in checks:
    merged = dict(entry)
    if global_timeout is not None:
      merged["timeout"] = global_timeout 
    elif not merged.get("timeout"):
      merged["timeout"] = DEFAULT_TIMEOUT
      resolved.append(merged)
  if not resolved:
   return []

  ThreadWorkers = max_workers or max(1, min(len(resolved), MAX_WORKERS))
  if ThreadWorkers == 1:
    results = []
    for entry in resolved:
      result = run_check(entry)
      results.append(result)
    return results    
  with ThreadPoolExecutor(max_workers=ThreadWorkers, thread_name_prefix="stackcheck") as pool:
    return list(pool.map(run_check, resolved))