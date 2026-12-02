"""
-> responsible for discovering the cheks types, record it and run it all with one methode
"""

from __future__ import annotations
import sys
import time
import urllib.parse
from dataclasses import dataclass, field
from typing import Any, Callable

from ..errors import ConfigError
from ..models import checkResult

#callable[argument, return]
checkFn= Callable[[dict[str, Any]], checkResult]

@dataclass(frozenset=True)
class checkspec:
  """ everery details about a check type"""
  name: str
  check: checkFn
  validate: Callable[[dict[str, Any], str], None]
  defaults: dict[str, Any] = field(default_factory= dict)
  allowed_keys: frozenset[str]= frozenset()

  @property
  def accepted_keys(self) -> frozenset[str]:
    return self.allowed_keys | {"type"}

#global dict to store checks
_REGISTRY: dict[str, checkspec]= {}


def _no_validate(cfg: dict[str, Any], ctx:str) -> None:
  """if module registers with no validate"""
  return None
def register(type_name: str) -> Callable[[checkFn],
  checkFn]:

    def decorator(fn: checkFn) -> checkFn:
        module = sys.modules[fn.__module__]
        _REGISTRY[type_name] = checkspec(
            name=type_name,
            check=fn,
            validate=getattr(module, "validate", _no_validate),
            defaults=dict(getattr(module, "DEFAULTS", {})),
            allowed_keys=frozenset(getattr(module, "ALLOWED_KEYS", ())),
        )
        return fn

    return decorator

def get_check(type_name: str)-> checkspec:
  try:
    return _REGISTRY[type_name]
  except KeyError:
    known= "," .join(sorted(_REGISTRY)) or "none registred"
    raise ConfigError(
      f"unkown check type {type_name}, (known types: {known})"
    ) from None

def known_types() -> list[str]:
  return sorted(_REGISTRY)

def display_target(cfg: dict[str, Any]) -> str:
  if "url" in cfg:
    parts= urllib.parse.urlsplit(str(cfg["url"]))
    target= parts.netloc + (parts.path or "")
    if parts.query:
      target= target + "?" + parts.query
    return target 
  if "host" in cfg or "port" in cfg:
    return f"{cfg.get('host','')}: {cfg.get('port', '')}" 

  for key in ("container","path"):
    if key in cfg :
      return str(cfg[key])
  return ""  

def run_check(cfg: dict[str, Any]) ->checkResult:
  start= time.perf_counter()
  try:
    result= get_check(str(cfg.get("type", ""))).check(cfg)
  except Exception as ex:
    result = checkResult(
      name=str(cfg.get("type", "unknown")),
      target=display_target(cfg),
      ok=False,
      details="error",
      error=f"{type(ex).__name__}: {ex}"      
    )
  result.duration_ms= round((time.perf_counter() - start)*1000, 2)
  return result


from . import docker 
from . import disk  
from . import http   
from . import memory  
from . import port  
