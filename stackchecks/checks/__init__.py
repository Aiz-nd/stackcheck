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
  #if module registers with no validate

def register(type_name: str)-> Callable[[checkFn],
  checkFn]:

  def decorator(fn: checkFn)-> checkFn:
    module =sys.modules[fn.__module__]
    _REGISTRY[type_name]= checkspec(
      name=type_name,
      check=fn,
      validate=getattr(module, "validate", _no_validate),
      defaults=dict(getattr(module, "DEFAULTS", {}))
      allowed_keys=frozenset(getattr(module, "ALLOWED_KEYS", ()))
    )
    return fn
  
  return decorator



