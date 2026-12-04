import socket
import subprocess
import urllib.error
from collections import namedtuple
from types import SimpleNamespace
import pytest

from stackchecks.models import checkResult
from stackchecks.checks import  http, port, docker, memory, disk 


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

#docker
def _fake_docker(monkeypatch, run_result, available="/usr/bin/docker"):
  monkeypatch.setattr(docker.shutil, "which", lambda name: available)
  monkeypatch.setattr(docker.subprocess, "run", lambda *a, **kw: run_result)


def test_docker_running(monkeypatch):
  _fake_docker(monkeypatch, SimpleNamespace(returncode=0, stdout="running\n", stderr=""))
  result = docker.check({"type": "docker", "container": "web"})
  assert result.ok is True
  assert result.details == "running"


def test_docker_wrong_state(monkeypatch):
    _fake_docker(monkeypatch, SimpleNamespace(returncode=0, stdout="exited\n", stderr=""))
    result = docker.check({"type": "docker", "container": "web"})
    assert result.ok is False
    assert result.details == "exited"
    assert "running" in (result.error or "")


def test_docker_custom_expected_status(monkeypatch):
    _fake_docker(monkeypatch, SimpleNamespace(returncode=0, stdout="paused\n", stderr=""))
    result = docker.check({"type": "docker", "container": "web", "expected_status": "paused"})
    assert result.ok is True


def test_docker_container_not_found(monkeypatch):
  _fake_docker(
    monkeypatch,
    SimpleNamespace(returncode=1, stdout="", stderr="Error: No such object: web\n"),
    )
  result = docker.check({"type": "docker", "container": "web"})
  assert result.ok is False
  assert result.details == "not found"


def test_docker_other_cli_error(monkeypatch):
  _fake_docker(
    monkeypatch,
    SimpleNamespace(returncode=2, stdout="", stderr="Cannot connect to the Docker daemon\n"),
  )
  result = docker.check({"type": "docker", "container": "web"})
  assert result.ok is False
  assert result.details == "error"


def test_docker_binary_missing(monkeypatch):
  monkeypatch.setattr(docker.shutil, "which", lambda name: None)
  result = docker.check({"type": "docker", "container": "web"})
  assert result.ok is False
  assert result.details == "unavailable"


def test_docker_inspect_timeout(monkeypatch):
  def _slow(*args, **kwargs):
    raise subprocess.TimeoutExpired(cmd="docker", timeout=0.2)

  monkeypatch.setattr(docker.shutil, "which", lambda name: "/usr/bin/docker")
  monkeypatch.setattr(docker.subprocess, "run", _slow)
  result = docker.check({"type": "docker", "container": "web", "timeout": 0.2})
  assert result.ok is False
  assert result.details == "timeout"


#memory

def test_memory_under_threshold(monkeypatch):
    monkeypatch.setattr(memory, "_memory_percent", lambda: 55.4)
    result = memory.check({"type": "memory", "threshold": 90})
    assert result.ok is True
    assert result.details == "55%"


def test_memory_over_threshold(monkeypatch):
    monkeypatch.setattr(memory, "_memory_percent", lambda: 91.0)
    result = memory.check({"type": "memory", "threshold": 90})
    assert result.ok is False
    assert "exceeds threshold 90" in (result.error or "")


def test_memory_default_threshold(monkeypatch):
    monkeypatch.setattr(memory, "_memory_percent", lambda: 89.9)
    result = memory.check({"type": "memory"})  # no threshold -> 90
    assert result.ok is True


def test_memory_unavailable(monkeypatch):
    def _boom():
        raise RuntimeError("no backend for this platform")

    monkeypatch.setattr(memory, "_memory_percent", _boom)
    result = memory.check({"type": "memory"})
    assert result.ok is False
    assert result.details == "unavailable"


def test_parse_meminfo():
    text = "MemTotal:  32000 kB\nMemAvailable:  8000 kB\nMemFree: 512 kB\nSwapTotal:  0 kB\n"
    info = memory.parse_meminfo(text)
    assert info["MemTotal"] == 32000
    assert info["MemAvailable"] == 8000
    assert info["MemFree"] == 512
    assert "MemAvailable:" not in memory.parse_meminfo("garbage line\n")


def test_proc_percent(tmp_path):
    info_file = tmp_path / "meminfo"
    info_file.write_text("MemTotal: 4000 kB\nMemAvailable: 1000 kB\n", encoding="utf-8")
    assert memory._proc_percent(info_file) == 75.0


def test_proc_percent_memfree_fallback(tmp_path):
    info_file = tmp_path / "meminfo"  # old kernels have no MemAvailable
    info_file.write_text("MemTotal: 2000 kB\nMemFree: 500 kB\n", encoding="utf-8")
    assert memory._proc_percent(info_file) == 75.0


def test_proc_percent_missing_total(tmp_path):
    info_file = tmp_path / "meminfo"
    info_file.write_text("SwapTotal: 0 kB\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="MemTotal"):
        memory._proc_percent(info_file)



#disk


def _mock_disk_usage(monkeypatch, total, used):
    monkeypatch.setattr(disk.shutil, "disk_usage", lambda path: _Usage(total, used, total - used))


def test_disk_under_threshold(monkeypatch):
    _mock_disk_usage(monkeypatch, 100, 54)
    result = disk.check({"type": "disk", "path": "/", "threshold": 90})
    assert result.ok is True
    assert result.details == "54%"


def test_disk_over_threshold(monkeypatch):
    _mock_disk_usage(monkeypatch, 100, 54)
    result = disk.check({"type": "disk", "path": "/", "threshold": 50})
    assert result.ok is False
    assert "exceeds threshold 50" in (result.error or "")


def test_disk_default_threshold(monkeypatch):
    _mock_disk_usage(monkeypatch, 10, 1)
    result = disk.check({"type": "disk", "path": "/"})  # no threshold -> 90
    assert result.ok is True


def test_disk_missing_path():
    result = disk.check({"type": "disk", "path": "/definitely/not/here"})
    assert result.ok is False
    assert result.details == "missing"


def test_disk_real_filesystem():
    result = disk.check({"type": "disk", "path": "/", "threshold": 99})
    assert result.ok is True
    assert result.details.endswith("%")

#models / registry
def test_check_result_to_dict_schema():
  data = checkResult("http", "x", True, "200", 12.345, None).to_dict()
  assert set(data) == {"name", "target", "ok", "details", "duration_ms", "error"}
  assert data["duration_ms"] == 12.35  # rounded for stable JSON output


def test_run_check_turns_crash_into_failed_result():
    from stackchecks.checks import run_check

    result = run_check({"type": "does-not-exist", "url": "http://x"})
    assert result.ok is False
    assert "does-not-exist" in (result.error or "")
    assert result.duration_ms >= 0
