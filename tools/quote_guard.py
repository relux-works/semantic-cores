"""Pre-merge quote-fidelity guard for judge and counterpart oracle launches.

A judge or counterpart oracle is measurement apparatus, not the thing under
test, so re-asking it for a quote it failed to copy is a legitimate second
sample.  The guard never repairs oracle output: it only checks that every
``output_quote`` is a literal substring of ``editor_output`` and every
``source_quote`` a literal substring of ``source_document`` (both read from the
private input embedded in the exact prompt that was sent), and re-asks the same
slice for the same judgment with correct quotes, at most ``MAX_QUOTE_REASKS``
times.  Every attempt is preserved on disk.  A re-asked attempt whose judgment
differs from the first attempt once quote-bearing wording is masked is a
divergence: it is reported and never promoted.  A mismatch that survives the
bound leaves the first attempt as the merge input, so the merge validators fail
closed exactly as they did without the guard.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

MAX_QUOTE_REASKS = 2
PRIVATE_INPUT_MARKERS = ("PRIVATE JUDGE INPUT:\n", "PRIVATE COUNTERPART INPUT:\n")
QUOTE_TARGETS = {"output_quote": "editor_output", "source_quote": "source_document"}
# Fields whose WORDING is masked before comparing attempts: the quote itself and
# the prose that explains it.  Masking hides wording only, never presence,
# absence or status: each such value is projected to a kind token (see
# ``value_kind``), so null vs quote, empty vs text, an ABSENT: record vs a
# substantive one, and a removed key all remain part of the compared judgment.
# Everything else (status, verdicts, facts, numeric_owners, ids) must be
# identical or the re-ask is a divergence.
QUOTE_BEARING_FIELDS = frozenset({"output_quote", "source_quote", "output_evidence", "rationale"})
ABSENCE_PREFIX = "ABSENT:"

REASK_PROMPT = (
    "\n\nQUOTE-FIDELITY RE-ASK\n"
    "Your previous answer to exactly this request is below, followed by the quotes in it "
    "that are not literal substrings of the text they claim to quote. Return the SAME "
    "judgment: do not change any status, verdict, seeded_defect, category check, "
    "introduced defect, readability, fact, numeric owner, id, or entry count. This is not "
    "a request for a fresh judgment. Only replace each listed quote with a span copied "
    "character for character from the named text. If no exact span exists for a listed "
    "output_quote, keep the judgment unchanged anyway; do not drop or soften the finding.\n"
)


class QuoteGuardUnavailable(ValueError):
    """Raised when the prompt carries no parsable private input to check against."""


def reference_texts(prompt_text: str) -> dict[str, str]:
    """Read the exact source_document and editor_output the oracle was shown."""

    for marker in PRIVATE_INPUT_MARKERS:
        index = prompt_text.rfind(marker)
        if index < 0:
            continue
        try:
            private_input = json.loads(prompt_text[index + len(marker):])
        except json.JSONDecodeError as error:
            raise QuoteGuardUnavailable(f"private input is not valid JSON: {error}") from error
        if not isinstance(private_input, dict):
            raise QuoteGuardUnavailable("private input is not an object")
        texts = {name: private_input.get(name) for name in QUOTE_TARGETS.values()}
        missing = sorted(name for name, value in texts.items() if not isinstance(value, str) or not value)
        if missing:
            raise QuoteGuardUnavailable("private input lacks " + ", ".join(missing))
        return texts  # type: ignore[return-value]
    raise QuoteGuardUnavailable("prompt carries no private input marker")


def quote_mismatches(document: object, texts: dict[str, str]) -> list[dict[str, str]]:
    """Return every string quote that is absent from the text it claims to quote."""

    mismatches: list[dict[str, str]] = []

    def walk(value: object, path: str) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                child_path = f"{path}.{key}"
                target = QUOTE_TARGETS.get(key)
                if target is not None and isinstance(child, str) and child not in texts[target]:
                    mismatches.append({"path": child_path, "field": key, "quote": child, "must_be_substring_of": target})
                walk(child, child_path)
        elif isinstance(value, list):
            for index, child in enumerate(value):
                walk(child, f"{path}[{index}]")

    walk(document, "$")
    return mismatches


def value_kind(value: object) -> object:
    """Project a quote-bearing value to what it asserts, dropping only its wording."""

    if value is None:
        return "null"
    if isinstance(value, str):
        if not value.strip():
            return "empty"
        if value.lstrip().upper().startswith(ABSENCE_PREFIX):
            return "absent-record"
        return "text"
    # A non-string value is not wording; compare it structurally.
    return judgment_projection(value)


def judgment_projection(value: object) -> object:
    """Mask quote-bearing wording so only the judgment itself is compared."""

    if isinstance(value, dict):
        return {
            key: value_kind(child) if key in QUOTE_BEARING_FIELDS else judgment_projection(child)
            for key, child in value.items()
        }
    if isinstance(value, list):
        return [judgment_projection(child) for child in value]
    return value


def build_reask_prompt(prompt_text: str, previous_raw: str, mismatches: list[dict[str, str]]) -> str:
    listed = [{key: item[key] for key in ("path", "quote", "must_be_substring_of")} for item in mismatches]
    return (
        prompt_text
        + REASK_PROMPT
        + "\nPREVIOUS ANSWER:\n"
        + previous_raw
        + "\n\nQUOTES NOT FOUND VERBATIM:\n"
        + json.dumps(listed, ensure_ascii=False, indent=2)
        + "\n"
    )


def attempt_path(output: Path, attempt: int) -> Path:
    return output.with_name(f"{output.stem}.attempt-{attempt}{output.suffix}")


def guard_record_path(output: Path) -> Path:
    return output.with_name(f"{output.stem}.quote-guard.json")


Call = Callable[[str, Path], dict[str, Any]]


def run_guarded(
    prompt_text: str,
    output: Path,
    call: Call,
    *,
    max_reasks: int = MAX_QUOTE_REASKS,
) -> dict[str, Any]:
    """Run one oracle slice with bounded quote-fidelity re-asks.

    ``call(prompt, destination)`` performs exactly one model call writing its
    last message to ``destination`` and returns ``exit_code``/``timed_out``/
    ``log`` keys.  ``output`` receives a byte copy of the promoted attempt: the
    first quote-clean, non-divergent attempt, or otherwise the first attempt.
    """

    if max_reasks < 0:
        raise ValueError("max_reasks must be non-negative")
    for path in (output, guard_record_path(output), *(attempt_path(output, n) for n in range(1, max_reasks + 2))):
        if path.exists():
            raise FileExistsError(f"refusing to overwrite oracle attempt: {path}")
    try:
        texts: dict[str, str] | None = reference_texts(prompt_text)
        unavailable = None
    except QuoteGuardUnavailable as error:
        texts, unavailable = None, str(error)

    attempts: list[dict[str, Any]] = []
    first_document: object = None
    promoted = 1
    status = "unchecked"
    current_prompt = prompt_text
    for number in range(1, max_reasks + 2):
        destination = attempt_path(output, number)
        result = call(current_prompt, destination)
        record: dict[str, Any] = {
            "attempt": number,
            "output": str(destination),
            "exit_code": result["exit_code"],
            "timed_out": result["timed_out"],
            "log": result.get("log"),
            "reask": number > 1,
        }
        attempts.append(record)
        if result["exit_code"] != 0 or not destination.is_file():
            status = "call-failed"
            break
        raw = destination.read_text(encoding="utf-8")
        try:
            document = json.loads(raw)
        except json.JSONDecodeError:
            # Unparsable output is left for the merge validators to refuse.
            status = "unparsable"
            break
        if number == 1:
            first_document = document
        elif judgment_projection(document) != judgment_projection(first_document):
            record["divergent_from_attempt_1"] = True
            status = "divergent"
            break
        if texts is None:
            status = "unchecked"
            break
        mismatches = quote_mismatches(document, texts)
        record["quote_mismatches"] = mismatches
        if not mismatches:
            status = "clean" if number == 1 else "clean-after-reask"
            promoted = number
            break
        if number == max_reasks + 1:
            status = "exhausted"
            break
        current_prompt = build_reask_prompt(prompt_text, raw, mismatches)

    promoted_path = attempt_path(output, promoted)
    if promoted_path.is_file():
        shutil.copyfile(promoted_path, output)
    guard = {
        "status": status,
        "max_reasks": max_reasks,
        "reasks": len(attempts) - 1,
        "promoted_attempt": promoted if promoted_path.is_file() else None,
        "unavailable_reason": unavailable,
        "attempts": attempts,
    }
    guard_record_path(output).write_text(json.dumps(guard, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return guard


def guard_passed(guard: dict[str, Any]) -> bool:
    """A launch passes only when quotes were checked and found clean without divergence."""

    return guard["status"] in {"clean", "clean-after-reask"}
