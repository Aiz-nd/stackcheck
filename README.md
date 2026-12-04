# stackchecks

A small health-check cli tool , that runs from the terminal. First you should write a YAML
file listing all what to monitor ( HTTP endpoints, TCP ports, Docker containers,
disk space, system memory ). then run one command. It prints a table, exits
`0` when everything is ok and `1` when something is down, which makes it a
drop-in for CI pipelines and cron jobs.

```

$ stackchecks run
STATUS  TYPE     TARGET               DETAILS  TIME    ERROR
✅      http     example.com          200      320ms
✅      port     localhost:5432       open     2ms
✅      docker   my-api               running  41ms
✅      disk     /                    54%      1ms
❌      memory   system               91%      1ms     memory usage 91% exceeds threshold 90%
5/6 checks passed
```

## Why stackchecks

- **Zero-dependency core** — only `pyyaml`; everything else is standard
  library (`socket`, `urllib.request`, `subprocess`, `shutil`).
- **Safe by design** — a crashing check (network hiccup, missing binary, a
  bug) becomes one failed line, never a traceback that kills the run.
- **Plugin architecture** — adding a check type means adding one file; no
  registration lists or config changes elsewhere.
- **CI-friendly** — stable exit codes, machine-readable `--json` output.

## Installation

```bash
pip install .            # core (memory check uses /proc/meminfo on Linux)
pip install .[memory]    # + psutil for portable memory checking
```

Python 3.10+ required.

## Usage

Write a `.yml file`:

```yaml
checks:
  - type: http
    url: https://example.com/health
    expected_status: 200

  - type: port
    host: localhost
    port: 5432

  - type: disk
    path: /
    threshold: 85

  - type: docker
    container: my-api

  - type: memory
    threshold: 80
```

Then:

```bash
stackchecks run                    # ./name.yml
stackchecks run infra.yml          # another config file
stackchecks run --json             # JSON array instead of the table
stackchecks run --timeout 5        # override every check's timeout
stackchecks run --no-color         # plain output
stackchecks list-types             # all registered check types
stackchecks --version
python -m stackchecks run          # module invocation also works
```

### Exit codes

| Code | Meaning                                   |
| ---- | ----------------------------------------- |
| 0    | all checks passed                         |
| 1    | at least one check failed                 |
| 2    | usage or configuration error              |
| 130  | interrupted with Ctrl-C                   |

### Colors

Colors are enabled automatically on a TTY, and disabled when the output is
redirected (pipes, CI logs), when `--no-color` is passed, or when the
`NO_COLOR` environment variable is set (https://no-color.org).

## Config reference

Every entry needs a `type`; the remaining keys depend on the type. Per-type
defaults are merged in automatically (`expected_status` → `200`, `threshold`
→ `90`, docker `expected_status` → `running`). Unknown keys and typos are
rejected at load time.

| Type     | Required keys        | Optional keys                              |
| -------- | -------------------- | ------------------------------------------ |
| `http`   | `url`                | `expected_status` (int), `timeout`         |
| `port`   | `host`, `port`       | `timeout`                                  |
| `docker` | `container`          | `expected_status` (state name), `timeout`  |
| `disk`   | `path`               | `threshold` (percent, default 90), `timeout` |
| `memory` | —                    | `threshold` (percent, default 90), `timeout` |

Notes:

- `timeout` is in seconds and must be `> 0`; `stackcheck run --timeout N`
  overrides every check's own value.
- docker `expected_status` is compared against the container state reported
  by `docker inspect` (`running`, `exited`, `paused`, …). A missing `docker`
  binary is reported as an unavailable check, not a crash.
- `docker` states: `created`, `running`, `paused`, `restarting`, `removing`,
  `exited`, `dead`.

## JSON output

`stackchecks run --json` prints an array of result objects with a stable
schema (safe for `jq`, log pipelines, CI summaries):

```json
[
  {
    "name": "port",
    "target": "localhost:5432",
    "ok": true,
    "details": "open",
    "duration_ms": 2.13,
    "error": null
  }
]
```
## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e .[dev]
pytest
```

Useful env vars: `NO_COLOR=1` (disable colors), `STACKCHECK_DEBUG=1`
(traceback instead of the compact error message, for bug reports).