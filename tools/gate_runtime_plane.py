#!/usr/bin/env python3
"""Fail closed when runtime CORE.md contains eval-plane metadata."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.contracts import CONTRACT_ID_PATTERN  # noqa: I001 - bootstrap path precedes this import


# These phrases are metadata markers, not ordinary writing guidance.  The
# contract-ID pattern itself remains shared with resolver.py through contracts.py.
EVAL_METADATA_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("taxonomy", re.compile(r"\btaxonomy(?:\.json)?\b", re.IGNORECASE)),
    (
        "contract metadata",
        re.compile(r"\bcontract[_ -]?ids?\b|\bcase[_ -]?ids?\b", re.IGNORECASE),
    ),
    (
        "coverage metadata",
        re.compile(r"\bcoverage\s+(?:matrix|report|data)\b|\bcoverage\s*[:=]", re.IGNORECASE),
    ),
    (
        "eval metadata",
        re.compile(
            r"\beval(?:uation)?\s+(?:metadata|plane|case|report)\b|"
            r"\beval(?:uation)?\s*[:=]",
            re.IGNORECASE,
        ),
    ),
    (
        "case taxonomy mapping",
        re.compile(r"\bcases?[- ]to[- ]invariants?\b", re.IGNORECASE),
    ),
    ("citation matrix", re.compile(r"\bcitation\s+matrix\b", re.IGNORECASE)),
    ("scoring instructions", re.compile(r"\bscoring\s+instructions?\b", re.IGNORECASE)),
    ("evaluation criteria", re.compile(r"\bevaluation\s+criteria\b", re.IGNORECASE)),
)


class RuntimePlaneError(ValueError):
    """A named runtime-plane read failure."""

    def __init__(self, code: str, source: str, detail: str) -> None:
        self.code = code
        self.source = source
        self.detail = detail
        super().__init__(f"{code}: {source}: {detail}")


@dataclass(frozen=True)
class Violation:
    code: str
    line: int
    column: int
    detail: str

    def format(self, source: Path) -> str:
        return f"{self.code}: {source}:{self.line}:{self.column}: {self.detail}"


def _location(text: str, index: int) -> tuple[int, int]:
    line = text.count("\n", 0, index) + 1
    previous_newline = text.rfind("\n", 0, index)
    column = index - previous_newline
    return line, column


def scan_text(text: str) -> tuple[Violation, ...]:
    """Return all runtime-plane violations in *text* in source order."""

    matches: list[tuple[int, Violation]] = []
    for match in re.finditer(CONTRACT_ID_PATTERN, text):
        line, column = _location(text, match.start())
        matches.append(
            (
                match.start(),
                Violation(
                    "CONTRACT_ID_LEAK",
                    line,
                    column,
                    f"contract ID {match.group(0)!r} is eval-plane metadata",
                ),
            )
        )
    for label, pattern in EVAL_METADATA_PATTERNS:
        for match in pattern.finditer(text):
            line, column = _location(text, match.start())
            matches.append(
                (
                    match.start(),
                    Violation(
                        "EVAL_METADATA_LEAK",
                        line,
                        column,
                        f"eval metadata marker {label!r} ({match.group(0)!r}) is not allowed",
                    ),
                )
            )
    matches.sort(key=lambda item: (item[0], item[1].code, item[1].detail))
    return tuple(violation for _, violation in matches)


def _core_file(value: str) -> Path:
    candidate = Path(value)
    if candidate.exists() or candidate.is_absolute():
        return candidate if candidate.is_file() else candidate / "CORE.md"
    return Path("cores") / value / "CORE.md"


def gate(core_file: Path) -> tuple[Violation, ...]:
    """Read and scan a runtime core file."""

    try:
        text = core_file.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise RuntimePlaneError("CORE_MISSING", str(core_file), "CORE.md does not exist") from error
    except (OSError, UnicodeDecodeError) as error:
        raise RuntimePlaneError("CORE_READ_ERROR", str(core_file), str(error)) from error
    return scan_text(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "core",
        nargs="?",
        default="cores/developer-writer",
        help="CORE.md path, core directory, or core name below cores/",
    )
    args = parser.parse_args(argv)
    core_file = _core_file(args.core)
    try:
        violations = gate(core_file)
    except RuntimePlaneError as error:
        print(error, file=sys.stderr)
        return 1
    if violations:
        for violation in violations:
            print(violation.format(core_file), file=sys.stderr)
        return 1

    print(f"OK: runtime plane clean: {core_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
