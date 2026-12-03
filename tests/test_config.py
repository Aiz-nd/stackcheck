import pytest

from stackchecks.config import load_config
from stackchecks.errors import ConfigError

GOOD = """\
checks:
  - type: http
    url: https://example.com/health
  - type: port
    host: localhost
    port: 5432
  - type: disk
    path: /
  - type: docker
    container: my-api
  - type: memory
"""

def _write(tmp_path, text, name="stackcheck.yml"):
  path = tmp_path / name
  path.write_text(text, encoding="utf-8")
  return str(path)


def test_load_returns_entries_in_order(tmp_path):
  checks = load_config(_write(tmp_path, GOOD))
  assert [c["type"] for c in checks] == ["http", "port", "disk", "docker", "memory"]


def test_load_merges_module_defaults(tmp_path):
  checks = load_config(_write(tmp_path, GOOD))
  assert checks[0]["expected_status"] == 200  # http
  assert checks[2]["threshold"] == 90  # disk
  assert checks[3]["expected_status"] == "running"  # docker
  assert checks[4]["threshold"] == 90  # memory


def test_explicit_values_win_over_defaults(tmp_path):
  text = "checks:\n  - type: http\n    url: http://x\n    expected_status: 204\n"
  (checks,) = load_config(_write(tmp_path, text))
  assert checks["expected_status"] == 204


def test_missing_file():
  with pytest.raises(ConfigError, match="not found"):
    load_config("/no/such/stackcheck.yml")


def test_empty_checks_list_allowed(tmp_path):
  assert load_config(_write(tmp_path, "checks: []\n")) == []


@pytest.mark.parametrize(
  "text, message",
  [
    ("checks: [ [", "not valid YAML"),
    ("- just\n- items\n", "top level must be a mapping"),
    ("foo: bar\n", "unknown top-level key"),
    ("notchecks: []\n", "unknown top-level key"),
    ("{}\n", "missing required key 'checks'"),
    ("checks: 3\n", "must be a list"),
    ("checks:\n  - just a string\n", "must be a mapping"),
    ("checks:\n  - port: 5432\n", "missing the 'type' key"),
    ("checks:\n  - type: 3\n", "'type' must be a string"),
    ("checks:\n  - type: carrier-pigeon\n", "unknown check type"),
    ("checks:\n  - type: http\n    url: http://x\n    wird: 1\n", "unknown key"),
    ("checks:\n  - type: port\n    host: localhost\n", "missing required key"),
    ("checks:\n  - type: port\n    host: h\n    port: 70000\n", "between 1 and 65535"),
    ("checks:\n  - type: http\n    url: ftp://example.com\n", "http:// or https://"),
    ("checks:\n  - type: disk\n    path: /\n    threshold: 101\n", r"range \(0, 100\]"),
    ("checks:\n  - type: http\n    url: http://x\n    timeout: 0\n", "greater than 0"),
    (
        "checks:\n  - type: docker\n    container: web\n    expected_status: galloping\n",
        "expected_status",
    ),
  ],
)
def test_invalid_configs(tmp_path, text, message):
  with pytest.raises(ConfigError, match=message):
    load_config(_write(tmp_path, text))


def test_error_names_file_and_check_index(tmp_path):
  with pytest.raises(ConfigError, match=r"check.yml, check #2"):
    load_config(
      _write(
        tmp_path,
        "checks:\n  - type: http\n    url: http://x\n  - type: nope\n",
        name="check.yml",
    )
    )
