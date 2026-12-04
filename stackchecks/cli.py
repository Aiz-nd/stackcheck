from __future__ import annotations
from . import __version__
from .config import DEFAULT_CONFIG_FILE

import os
import sys
import argparse
import json
from typing import Sequence

from . import __version__
from .checks import known_types
from .config import DEFAULT_CONFIG_FILE, load_config
from .errors import ConfigError
from .reporter import print_table
from .runner import run_checks

def possitive_seconds(sec: str)->float:
  try:
    value= float(sec)
  except ValueError:
    raise argparse.ArgumentTypeError(f"{sec} is not a number")
  if value<=0:
    raise argparse.ArgumentTypeError("number must be >=0")
  return value

def cli_build() -> argparse.ArgumentParser:
  parser= argparse.ArgumentParser(
    prog= "stackchecks",
    description="a CLI tool to check your stack from the terminal",
    epilog="Exit codes: 0: All checks passed, 1: Atleast one failed, 2: config/usage error."
  )
  parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

  sub=parser.add_subparsers(dest="command", metavar="COMMAND", required=True)
  run_p= sub.add_parser("run", help="run checks from config file")
  run_p.add_argument(
    "config_file",
    nargs="?",
    metavar="CONGIG_FILE",
    help=f"It should be a YAML file to use (default: {DEFAULT_CONFIG_FILE})"
  )

  run_p.add_argument(
    "--timeout",
    type= possitive_seconds,
    metavar="SECONDS",
    default=None,
    help="ovveride the time of every check"
  )

  run_p.add_argument(
    "--json",
    action= "store_true",
    dest="as_json",
    help="output with JSON format",
  )

  run_p.add_argument(
    "--no-color",
    action= "store_true",
    help="disable coolored output"
  )

  sub.add_parser(
    "list-types",
    help="list all available types names"
  )

  return parser


def main (argv: Sequence[str] | None= None)-> int:
  """entry point it returns exit code"""
  try:
    args = cli_build().parse_args(argv)
  except SystemExit as se:
    return int(se.code or 0)
  try:
    if args.command == "run":
      return _cmd_run(args)
    if args.command == "list-types":
      return _cmd_list_types()
  except KeyboardInterrupt:
    print("stackchecks: interrupted", file=sys.stderr)
    return 130
  except ConfigError as exc:  # defensive: per-check config errors escaping late
    print(f"stackchecks: config error: {exc}", file=sys.stderr)
    return 2
  except Exception as exc:
    if os.environ.get("STACKCHECK_DEBUG"):
      raise
    print(f"stackchecks: unexpected error: {type(exc).__name__}: {exc}", file=sys.stderr)
    return 2
  return 2 # argparse refuse tovrun without a subcommande



def _cmd_run(args: argparse.Namespace) -> int:
  try:
    checks = load_config(args.config_file)
  except ConfigError as exc:
    print(f"stackchecks: {exc}", file=sys.stderr)
    return 2

  results = run_checks(checks, global_timeout=args.timeout)
  if args.as_json:
    print(json.dumps([result.to_dict() for result in results], indent=2))
  else:
    print_table(results, color=False if args.no_color else None)
  return 0 if all(result.ok for result in results) else 1




def _cmd_list_types() -> int:
  """Implement ``stackchecks list-types``: one registered type per line."""
  print("\n".join(known_types()))
  return 0
  


