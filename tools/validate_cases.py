#!/usr/bin/env python3
"""Validate labelled eval case files without resolving their taxonomy keys."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.case_schema import CaseValidationError, validate_case_directory


def _cases_path(value: str) -> Path:
    candidate = Path(value)
    if candidate.exists() or candidate.is_absolute():
        return candidate
    return Path("cores") / value / "cases"


def validate(cases_dir: Path) -> int:
    """Validate all cases and return the number of valid files."""

    return len(validate_case_directory(cases_dir))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "cases",
        nargs="?",
        default="cores/developer-writer/cases",
        help="cases directory or core name below cores/",
    )
    args = parser.parse_args(argv)
    try:
        count = validate(_cases_path(args.cases))
    except CaseValidationError as error:
        print(error, file=sys.stderr)
        return 1

    print(f"OK: validated {count} case files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
