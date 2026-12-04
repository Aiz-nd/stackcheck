"""CLI integration tests — run the real CLI via `python -m stackcheck`."""

import io
import json
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from stackchecks import reporter
from stackchecks.models import checkResult

CLI = [sys.executable, "-m", "stackcheck"]
SAMPLE = Path(__file__).parent / "fixtures" / "sample.yml"


def _cli(*args):
    return subprocess.run([*CLI, *map(str, args)], capture_output=True, text=True)


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _write_config(tmp_path, text, name="stackcheck.yml"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


# ------------------------------------------------------------ basic CLI ----


def test_version_exits_zero():
    result = _cli("--version")
    assert result.returncode == 0
    assert "stackcheck" in result.stdout


def test_list_types_lists_all_builtin_checks():
    result = _cli("list-types")
    assert result.returncode == 0
    assert {"disk", "docker", "http", "memory", "port"} <= set(result.stdout.split())


def test_run_sample_config_passes_end_to_end():
    result = _cli("run", SAMPLE)
    assert result.returncode == 0, result.stderr
    assert "checks passed" in result.stdout


def test_run_with_timeout_override_flag():
    result = _cli("run", SAMPLE, "--timeout", "5")
    assert result.returncode == 0, result.stderr


def test_no_command_prints_usage_and_exits_two():
    result = _cli()
    assert result.returncode == 2
    assert "usage:" in result.stderr


# ------------------------------------------------------- exit codes 1/2 ----


def test_run_missing_config_exits_two():
    result = _cli("run", "/no/such/stackcheck.yml")
    assert result.returncode == 2
    assert "not found" in result.stderr


def test_run_invalid_yaml_exits_two(tmp_path):
    config = _write_config(tmp_path, "checks: [ [")
    result = _cli("run", config)
    assert result.returncode == 2
    assert "YAML" in result.stderr


def test_run_failing_check_exits_one(tmp_path):
    config = _write_config(
        tmp_path,
        "checks:\n  - type: port\n    host: 127.0.0.1\n"
        f"    port: {_free_port()}\n    timeout: 2\n",
    )
    result = _cli("run", config)
    assert result.returncode == 1
    assert "0/1 checks passed" in result.stdout
    assert "closed" in result.stdout


def test_run_mixed_checks_summary_counts(tmp_path):
    config = _write_config(
        tmp_path,
        "checks:\n"
        f"  - type: port\n    host: 127.0.0.1\n    port: {_free_port()}\n    timeout: 2\n"
        "  - type: disk\n    path: /\n    threshold: 99\n",
    )
    result = _cli("run", config)
    assert result.returncode == 1
    assert "1/2 checks passed" in result.stdout


# ------------------------------------------------------------- --json ----


def test_json_output_is_array_of_result_dicts():
    result = _cli("run", SAMPLE, "--json")
    assert result.returncode == 0
    payload = json.loads(result.stdout)  # raises if stdout is not pure JSON
    assert isinstance(payload, list)
    assert len(payload) == 2
    assert set(payload[0]) == {"name", "target", "ok", "details", "duration_ms", "error"}
    assert all(item["ok"] for item in payload)


def test_json_output_has_no_ansi_codes():
    result = _cli("run", SAMPLE, "--json")
    assert "\x1b[" not in result.stdout


# ---------------------------------------------------------- --no-color ----


def test_no_color_flag_accepted():
    result = _cli("run", SAMPLE, "--no-color")
    assert result.returncode == 0, result.stderr
    # captured (non-TTY) output is uncolored anyway; assert no escapes leaked
    assert "\x1b[" not in result.stdout


# -------------------------------------------------------- reporter unit ----


class _TTY(io.StringIO):
    """StringIO that pretends to be a UTF-8 terminal."""

    encoding = "utf-8"

    def isatty(self):
        return True


_RESULTS = [
    checkResult("port", "127.0.0.1:5432", True, "open", 3.2),
    checkResult("docker", "web", False, "exited", 5.0, "container status is 'exited'"),
]


def test_reporter_colors_and_summary(monkeypatch):
    stream = _TTY()
    reporter.print_table(_RESULTS, stream=stream, color=True)
    out = stream.getvalue()
    assert "\x1b[31m" in out  # red for the failed line / red summary
    assert reporter._PASS_MARK in out
    assert "summary" not in out
    assert "1/2 checks passed" in out


def test_reporter_no_color_env_wins(monkeypatch):
    monkeypatch.setenv("NO_COLOR", "1")
    stream = _TTY()
    reporter.print_table(_RESULTS, stream=stream, color=None)  # autodetect path
    assert "\x1b[" not in stream.getvalue()


def test_reporter_header_columns():
    stream = _TTY()
    reporter.print_table(_RESULTS, stream=stream, color=False)
    assert "STATUS" in stream.getvalue() and "ERROR" in stream.getvalue()


def test_reporter_empty_results():
    stream = _TTY()
    reporter.print_table([], stream=stream, color=False)
    assert "no checks configured" in stream.getvalue()


def test_reporter_format_duration():
    assert reporter.format_duration(253.4) == "253ms"
    assert reporter.format_duration(1234.0) == "1.23s"
