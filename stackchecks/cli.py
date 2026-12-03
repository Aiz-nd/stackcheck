
from . import __version__
from __future__ import annotations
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
    prog= "stackcheck",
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






def _cmd_list_types() -> int:
  """Implement ``stackcheck list-types``: one registered type per line."""
  print("\n".join(known_types()))
  return 0
  


