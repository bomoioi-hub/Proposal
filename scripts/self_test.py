#!/usr/bin/env python3
"""Check the installation: dependencies, optional tools, then the test suite.

  python self_test.py           # full check
  python self_test.py --quick   # dependencies only
"""
from __future__ import annotations

import argparse
import importlib.metadata
import subprocess
import sys

from common import SKILL_ROOT, run_cli


def main() -> int:
    parser = argparse.ArgumentParser(description="Check the installation.")
    parser.add_argument("--quick", action="store_true", help="check dependencies only")
    args = parser.parse_args()
    ready = sys.version_info >= (3, 10)
    print(f"Python {sys.version.split()[0]}: {'ok' if ready else 'needs 3.10 or newer'}")
    for package, purpose in (("python-docx", "creates documents"), ("pypdf", "reads PDF files")):
        try:
            print(f"{package} {importlib.metadata.version(package)}: ok")
        except importlib.metadata.PackageNotFoundError:
            ready = False
            print(f"{package}: MISSING ({purpose}). Run: python -m pip install -r requirements.txt")
    if ready:
        from render import find_soffice
        print("LibreOffice: " + ("found, layout checks are on" if find_soffice() else "not found (optional; layout checks are off)"))
    if args.quick or not ready:
        return 0 if ready else 1
    return subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=SKILL_ROOT).returncode


if __name__ == "__main__":
    run_cli(main)
