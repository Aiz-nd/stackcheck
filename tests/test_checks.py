import socket
import subprocess
import urllib.error
from collections import namedtuple
from types import SimpleNamespace
import pytest

from stackchecks.models import checkResult
from stackchecks.checks import  http, port
_Usage = namedtuple("usage", ["total", "used", "free"])


class _FakeResponse:
  def __init__(self, status: int) -> None:
    self.status = status

  def __enter__(self) -> "_FakeResponse":
   return self

  def __exit__(self, *exc: object) -> bool:
    return False


#http

def _mock_urlopen(monkeypatch, behavior):
  monkeypatch.setattr(http.urllib.request, "urlopen", lambda req, timeout=None: behavior(req, timeout))


def test_http_ok(monkeypatch):
  _mock_urlopen(monkeypatch, lambda req, timeout=None: _FakeResponse(200))
  result = http.check({"type": "http", "url": "https://example.com/health"})
  assert result.ok is True
  assert result.details == "200"
  assert result.target == "example.com/health"


def test_http_status_mismatch(monkeypatch):
  _mock_urlopen(monkeypatch, lambda req, timeout=None: _FakeResponse(503))
  result = http.check({"type": "http", "url": "http://x/api", "expected_status": 200})
  assert result.ok is False
  assert result.details == "503"
  assert "200" in (result.error or "")


def test_http_error_response_counts_as_status(monkeypatch):
  def _raise(req, timeout=None):
    raise urllib.error.HTTPError("http://x/missing", 404, "Not Found", None, None)

  _mock_urlopen(monkeypatch, _raise)
  result = http.check({"type": "http", "url": "http://x/missing"})
  assert result.ok is False
  assert result.details == "404"


def test_http_unreachable(monkeypatch):
  def _raise(req, timeout=None):
    raise urllib.error.URLError("getaddrinfo failed")

  _mock_urlopen(monkeypatch, _raise)
  result = http.check({"type": "http", "url": "http://nope.invalid/x"})
  assert result.ok is False
  assert result.details == "unreachable"
  assert "getaddrinfo" in (result.error or "")


def test_http_expected_500_is_valid(monkeypatch):
  _mock_urlopen(monkeypatch, lambda req, timeout=None: _FakeResponse(500))
  result = http.check({"type": "http", "url": "http://x/broken", "expected_status": 500})
  assert result.ok is True


#port

def test_port_open_real_loopback():
  with socket.socket() as listener:
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    number = listener.getsockname()[1]
    result = port.check({"type": "port", "host": "127.0.0.1", "port": number, "timeout": 2})
  assert result.ok is True
  assert result.details == "open"
  assert result.target == f"127.0.0.1:{number}"


def test_port_refused(monkeypatch):
  def _refused(*args, **kwargs):
    raise ConnectionRefusedError("[Errno 111] Connection refused")

  monkeypatch.setattr(port.socket, "create_connection", _refused)
  result = port.check({"type": "port", "host": "localhost", "port": 59999})
  assert result.ok is False
  assert result.details == "closed"
  assert result.error


def test_port_result_schema_from_open_socket(monkeypatch):
  def _connect(*args, **kwargs):
    return socket.socket()

  monkeypatch.setattr(port.socket, "create_connection", _connect)
  result = port.check({"type": "port", "host": "h", "port": 1})
  assert result.ok is True
  assert result.to_dict()["error"] is None


def test_check_result_to_dict_schema():
    data = ("http", "x", True, "200", 12.345, None).to_dict()
    assert set(data) == {"name", "target", "ok", "details", "duration_ms", "error"}
    assert data["duration_ms"] == 12.35  # rounded for stable JSON output


def test_run_check_turns_crash_into_failed_result():
    from stackchecks.checks import run_check

    result = run_check({"type": "does-not-exist", "url": "http://x"})
    assert result.ok is False
    assert "does-not-exist" in (result.error or "")
    assert result.duration_ms >= 0
