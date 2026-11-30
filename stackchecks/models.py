"""
this data structures is shared by every part of this tool
"""

from dataclasses import dataclass
from __future__ import annotations

@dataclass
class checkResult:
  name:str
  target:str
  ok: bool
  details:str=""
  duration_ms: float= 0.0
  """ 'error' optional longer message"""
  error: str | None= None

  def to_dict(self) ->dict[str, object]:
    return{
      "name": self.name,
      "target":self.target,
      "ok":self.ok,
      "details":self.details,
      "duration_ms":self.duration_ms,
      "error":self.error 
    }