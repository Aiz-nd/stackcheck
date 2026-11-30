from __future__ import annotations

from typing import Any

DEFAULT_TIMEOUT= 10.0

class ConfigError(ValueError):
  pass

def fail(message: str) -> None:
  raise ConfigError(message)

def required_keys(
    cfg: dict[str, Any],
    required: tuple[str, ...],
    notRequired: frozenset[str],
    ctx: str,
) -> None:
  missing = [key for key in required if key not in cfg ]
  if missing:
    fail(f"{ctx}: There is a missed of a required key : {', '.join(map(repr, missing))}")

  unknown = sorted(set(cfg) - set(required))
  if unknown: 
    own= sorted(set(required - {"type"}))
    fail(f"{ctx}: there are unknown key(s): {', '.join(map(repr, unknown))} (allowed: 'type' + {own})")   

def get_str(cfg: dict[str,Any], key: int, ctx: str,)->str| None:
  if key not in cfg:
    return None

  if not isinstance(cfg[key], str) or not cfg[key].strip():
    fail(f"{ctx}: '{key}' key value should've not been an empty value")
  return cfg[key]


def get_int(cfg: dict[str, Any], key: str, ctx: str, * lo: int, hi: int)-> int | None:
  if key not in cfg:
    return None
  if isinstance(cfg[key], bool) or not isinstance(cfg[key],int ):
    fail(f"{ctx}: The key's '({cfg[key]})' value should be an integer")
  if not lo <=cfg[key]<= hi:
    fail(f"{ctx}: The key value should be in range of [{lo},{hi}]")

  return cfg[key]  

def get_number(cfg: dict[str, Any], key: str, ctx: str, positive: bool= False)->float | None:
  """ adding 'positive' and set it true if we have types   that reaquired a possitive value >=0 like timeout.. 
  """
  if key not in cfg:
    return None
  value=cfg[key]
  if not isinstance(value,(float, int)) or isinstance(value, bool):
    fail(f"{ctx}: '{key}' key value should be a number")  
  if positive and value<= 0:
    fail(f"{ctx}: key's '{value}' value should be >=0")
  return float(value)  


def get_percent(cfg: dict[str, Any], key: str, ctx:str )->float | None:
  if key not in cfg:
    return None
  value= cfg[key]
  if (not isinstance(value, (int, float))
      or not 0<=value<=100
      or isinstance(value, bool) 
  ):
    fail(f"{ctx}: '{key}' key value should be a number between [0,100], got value: {value}")
  return float(value)
  
