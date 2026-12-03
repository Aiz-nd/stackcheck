from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .checks import get_check
from .errors import ConfigError

DEFAULT_CONFIG_FILE="stackcheck.yaml"

_ALLOWEWED_TOP_LEVEL= frozenset({"checks"}) 

def load_config(path: str | Path= DEFAULT_CONFIG_FILE) -> list[dict[str, any]]:
  file = Path(path)
  if not file.is_file():
    raise ConfigError(f"config file not found: {file}")

  try :
    data= yaml.safe_load(file.read_text(encoding="UTF-8"))
  except yaml.YAMLError as err:
    raise ConfigError(f"{file} is not valid YAML:\n{err}") from None

  if not isinstance(data, dict):
    raise ConfigError(f"{file}: file must begin with 'checks' key")

  unknown = sorted(set(data) - _ALLOWEWED_TOP_LEVEL)
  if unknown:
    raise ConfigError(
    f"{file}: unknown key(s) {', '.join(map(repr, unknown))} (allowed: 'checks')")

  if "checks" not in data:
    raise ConfigError(f"{file}: missing required key 'checks'")

  raw= data["checks"]
  if not isinstance(raw, list):
    raise ConfigError(f"{file}: checks must be a list of check entries ")

  result= []
  for index, entry in enumerate(raw, start=1):
    result.append(_load_entry(entry, context=f"{file}, check #{index}"))
  return result




def _load_entry(entry: Any, * context: str)-> dict[str,  Any]:
  if not isinstance(entry, dict):
    raise ConfigError(
      f"{context}: every entry under 'checks' must be a mapping like "
      f"{{type: http, ...}}, got {type(entry).__name__}"
    )
  if "type" not in entry:
    raise ConfigError(f"{context}: entry is missing the 'type' key")
  
  type_name = entry["type"]
  if not isinstance(type_name, str):
    raise ConfigError(f"{context}: 'type' must be a string, got {type_name!r}")

  try:
    spec= get_check(type_name)
  except ConfigError as err:
    raise ConfigError (f"{context}: {err}") from None  

  """
    'merged': we get user value over module defaults 
  """
  merged = {**spec.defaults, **entry}
  spec.validate(merged,context)

  return merged
  

  