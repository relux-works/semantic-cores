"""Shared contract-ID vocabulary used by eval-plane tools.

The pattern is deliberately kept in this module so the resolver and the
runtime-plane gate cannot drift into recognizing different IDs.
"""

from __future__ import annotations

import re

# Contract IDs have an uppercase, hyphen-separated namespace with at least one
# named segment before the numeric suffix, for example ``CAV-SEM-02``.  A
# single-prefix domain identifier such as ``T-209`` is not eval metadata and
# must remain usable in a case prompt.
CONTRACT_ID_PATTERN = r"\b[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+-[0-9]+\b"
CONTRACT_ID_RE = re.compile(CONTRACT_ID_PATTERN)


def find_contract_ids(value: str) -> tuple[str, ...]:
    """Return contract IDs found in *value*, in source order."""

    return tuple(match.group(0) for match in CONTRACT_ID_RE.finditer(value))


def is_contract_id(value: object) -> bool:
    """Return whether *value* is one complete canonical contract ID."""

    return isinstance(value, str) and CONTRACT_ID_RE.fullmatch(value) is not None
