#!/usr/bin/env python3
"""Fail closed on a broken contrastive control in a core's eval cases.

A case may carry ``samples``: pairs of concrete texts, one that violates the
invariant and one precise rewrite of it in the same language.  Those pairs are
the evidence that an invariant is about something real, so a pair that does not
hold up is a defect in the evidence, not an inconvenience.  This gate checks,
per pair: that the declared language is supported and actually dominates both
texts, that the violating text carries the symptoms it declares as far as a
symptom can be decided mechanically, that the rewrite no longer carries them,
that the rewrite did not buy its clarity by dropping a number or an identifier
the original stated, and that the rewrite survives the word-choice gate.  Per
case it also requires more than one language and at least one held-out pair, so
a case cannot rest entirely on the paragraph its invariant was extracted from.

Stated bound, and the reason this gate is never pointed at an article: it does
not judge whether a text is readable.  The one symptom it can decide —
a placeholder reference standing in for a thing the sentence never names — also
occurs in prose that reads perfectly well, measured over this project's own
pinned corpus in ``docs/research/comprehension-failures.md``.  Inside a
labelled control the construction is a property the control claims to have and
the rewrite claims to have removed, which is checkable; in an article it is a
symptom a reader or a model judge has to weigh, which is not.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.case_schema import Case, CaseValidationError, Sample, validate_case_directory
from tools.gate_word_choice import (
    LANGUAGE_SCRIPTS,
    POLICY_FILE_NAME,
    Policy,
    WordChoiceError,
    extract_prose,
    load_policy,
    scan_text,
)

# Script classification and the dominance threshold are taken from the
# word-choice gate rather than reimplemented here, so the two gates cannot drift
# into disagreeing about which language a text is written in.
from tools.gate_word_choice import _letters_by_script as letters_by_script

# The named facets of the comprehension failure class a control may declare.
# Only the first is decidable from the text alone; the rest are declared for a
# reader or a model judge and are deliberately not inferred here.
SYMPTOMS: frozenset[str] = frozenset(
    {"unnamed-referent", "absent-actor", "unstated-comparison", "calqued-causal-chain"}
)
MECHANICAL_SYMPTOMS: frozenset[str] = frozenset({"unnamed-referent"})

# A case's pairs must cover more than one language and include at least one
# subject the invariant was not extracted from.
REQUIRED_LANGUAGE_COUNT = 2

# A placeholder reference: a demonstrative head that stands in for a thing and
# is expanded by a relative clause instead of being named.  Both entries are
# closed-class grammar, not a list of disallowed wordings.
PLACEHOLDER_PATTERNS: dict[str, tuple[re.Pattern[str], ...]] = {
    "CYRILLIC": (
        re.compile(
            r"(?<![\w-])(?:то|того|тому|тем|том)\s*,?\s+(?:что|чего|чему|чем)(?![\w-])",
            re.IGNORECASE,
        ),
    ),
    "LATIN": (
        re.compile(r"(?<![\w-])what(?:ever)?(?![\w-])", re.IGNORECASE),
        re.compile(r"(?<![\w-])whichever(?![\w-])", re.IGNORECASE),
        re.compile(r"(?<![\w-])that\s+which(?![\w-])", re.IGNORECASE),
        re.compile(
            r"(?<![\w-])the\s+(?:thing|things|one|ones|part|parts)\s+(?:that|which)(?![\w-])",
            re.IGNORECASE,
        ),
    ),
}

# A figure the rewrite has to keep.  Digit-group spaces are collapsed first, so
# "12 000" and "12000" are the same figure.
_DIGIT_GROUP_SPACE_RE = re.compile(r"(?<=\d)[   ](?=\d)")
_NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*")
# A figure is matched whole: it may not continue into further digits or into a
# decimal part on either side, so "3" is not found inside "13" or "3,5".
_FIGURE_BOUNDARY_BEFORE = r"(?<!\d)(?<!\d[.,])"
_FIGURE_BOUNDARY_AFTER = r"(?![.,]?\d)"
# An identifier the rewrite has to keep: a code span, a snake_case token, or a
# token with an inner capital.
_CODE_SPAN_RE = re.compile(r"(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.DOTALL)
_SNAKE_CASE_RE = re.compile(r"(?<![\w-])[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+(?![\w-])")
_INNER_CAPITAL_RE = re.compile(r"(?<![\w-])[A-Za-z][a-z0-9]+[A-Z][A-Za-z0-9]*(?![\w-])")


class CaseSampleError(ValueError):
    """A named, fail-closed gate failure that is not a control defect."""

    def __init__(self, code: str, source: str, detail: str) -> None:
        self.code = code
        self.source = source
        self.detail = detail
        super().__init__(f"{code}: {source}: {detail}")


@dataclass(frozen=True)
class Violation:
    code: str
    case_id: str
    sample_id: str
    side: str
    detail: str

    def format(self) -> str:
        location = f"{self.case_id}:{self.sample_id}:{self.side}"
        return f"{self.code}: {location}: {self.detail}"


@dataclass(frozen=True)
class Report:
    core: str
    cases_with_samples: int
    samples: int
    held_out_samples: int
    languages: tuple[str, ...]
    mechanical_checks: int
    preserved_terms: int
    violations: tuple[Violation, ...]

    def summary(self) -> str:
        return (
            f"core={self.core}; cases with samples {self.cases_with_samples}; "
            f"pairs {self.samples} ({self.held_out_samples} held out) in "
            f"{len(self.languages)} languages: {', '.join(self.languages)}; "
            f"mechanically checked symptoms {self.mechanical_checks}; "
            f"preserved terms {self.preserved_terms}; violations {len(self.violations)}"
        )

    def as_json(self) -> dict[str, Any]:
        return {
            "core": self.core,
            "cases_with_samples": self.cases_with_samples,
            "samples": self.samples,
            "held_out_samples": self.held_out_samples,
            "languages": list(self.languages),
            "mechanical_checks": self.mechanical_checks,
            "preserved_terms": self.preserved_terms,
            "violation_count": len(self.violations),
            "violations": [
                {
                    "code": violation.code,
                    "case": violation.case_id,
                    "sample": violation.sample_id,
                    "side": violation.side,
                    "detail": violation.detail,
                }
                for violation in self.violations
            ],
        }


def find_placeholders(text: str, language: str) -> tuple[str, ...]:
    """Return the placeholder-reference constructions found in *text*'s prose."""

    prose = extract_prose(text)
    found: list[str] = []
    for pattern in PLACEHOLDER_PATTERNS[LANGUAGE_SCRIPTS[language]]:
        found.extend(match.group(0) for match in pattern.finditer(prose))
    return tuple(found)


def find_terms(text: str) -> tuple[str, ...]:
    """Return the figures and identifiers a rewrite of *text* has to keep."""

    terms: list[str] = []
    seen: set[str] = set()
    collapsed = _DIGIT_GROUP_SPACE_RE.sub("", text)
    candidates = [match.group(0) for match in _NUMBER_RE.finditer(collapsed)]
    candidates += [match.group(2).strip() for match in _CODE_SPAN_RE.finditer(text)]
    candidates += [match.group(0) for match in _SNAKE_CASE_RE.finditer(text)]
    candidates += [match.group(0) for match in _INNER_CAPITAL_RE.finditer(text)]
    for candidate in candidates:
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        terms.append(candidate)
    return tuple(terms)


def _figure_present(figure: str, collapsed_text: str) -> bool:
    """True when *figure* appears whole in the digit-group-normalised text."""

    pattern = _FIGURE_BOUNDARY_BEFORE + re.escape(figure) + _FIGURE_BOUNDARY_AFTER
    return re.search(pattern, collapsed_text) is not None


def _term_present(term: str, text: str, collapsed_text: str) -> bool:
    """True when the rewrite still states *term*: a figure whole, an identifier verbatim.

    An identifier is matched as a substring of the rewrite, which is a stated
    bound: a code span may contain any text, and an identifier that survives as
    part of a longer one is counted as kept.
    """

    if _NUMBER_RE.fullmatch(term):
        return _figure_present(term, collapsed_text)
    return term in text


def _dominant(text: str, language: str) -> bool:
    letters = letters_by_script(text)
    total = sum(letters.values())
    if total == 0:
        return False
    return letters.get(LANGUAGE_SCRIPTS[language], 0) * 2 > total


def _check_sample(
    case: Case, sample: Sample, policy_cache: dict[str, Policy], core: Path
) -> tuple[list[Violation], int, int]:
    """Check one contrastive pair; return its violations and measured counts."""

    violations: list[Violation] = []
    language = sample.language
    if language not in LANGUAGE_SCRIPTS:
        supported = ", ".join(sorted(LANGUAGE_SCRIPTS))
        raise CaseSampleError(
            "SAMPLE_LANGUAGE_UNSUPPORTED",
            f"{case.case_id}:{sample.sample_id}",
            f"declared language {language!r} is not one of: {supported}",
        )
    unknown = sorted(set(sample.violating.symptoms) - SYMPTOMS)
    if unknown:
        known = ", ".join(sorted(SYMPTOMS))
        raise CaseSampleError(
            "SAMPLE_SYMPTOM_UNKNOWN",
            f"{case.case_id}:{sample.sample_id}",
            f"symptom {unknown[0]!r} is not one of: {known}",
        )

    sides = (("violating", sample.violating.text), ("satisfying", sample.satisfying.text))
    dominant = True
    for side, text in sides:
        if not _dominant(text, language):
            dominant = False
            violations.append(
                Violation(
                    "SAMPLE_SCRIPT_MISMATCH",
                    case.case_id,
                    sample.sample_id,
                    side,
                    f"text is not written in {language!r}, so this pair does not contrast "
                    "two texts in one language",
                )
            )

    if sample.violating.text.strip() == sample.satisfying.text.strip():
        violations.append(
            Violation(
                "SAMPLE_TEXTS_IDENTICAL",
                case.case_id,
                sample.sample_id,
                "satisfying",
                "the rewrite is the violating text, so the pair contrasts nothing",
            )
        )

    mechanical = sorted(set(sample.violating.symptoms) & MECHANICAL_SYMPTOMS)
    mechanical_checks = 0
    if mechanical and dominant:
        mechanical_checks = len(mechanical)
        violating_hits = find_placeholders(sample.violating.text, language)
        if not violating_hits:
            violations.append(
                Violation(
                    "SAMPLE_SYMPTOM_ABSENT",
                    case.case_id,
                    sample.sample_id,
                    "violating",
                    f"the pair declares {mechanical[0]!r} but the text carries no placeholder "
                    "reference, so it is not the control it claims to be",
                )
            )
        leaked = find_placeholders(sample.satisfying.text, language)
        if leaked:
            violations.append(
                Violation(
                    "SAMPLE_SYMPTOM_LEAKED",
                    case.case_id,
                    sample.sample_id,
                    "satisfying",
                    f"the rewrite still carries the placeholder reference {leaked[0]!r} the pair "
                    f"declares as {mechanical[0]!r}",
                )
            )

    preserved = 0
    satisfying_collapsed = _DIGIT_GROUP_SPACE_RE.sub("", sample.satisfying.text)
    for term in find_terms(sample.violating.text):
        if _term_present(term, sample.satisfying.text, satisfying_collapsed):
            preserved += 1
            continue
        violations.append(
            Violation(
                "SAMPLE_TERM_DROPPED",
                case.case_id,
                sample.sample_id,
                "satisfying",
                f"the violating text states {term!r} and the rewrite does not; a clearer text "
                "may not drop a figure or an identifier the original stated",
            )
        )

    if dominant:
        policy = policy_cache.get(language)
        if policy is None:
            policy = load_policy(core / POLICY_FILE_NAME, language)
            policy_cache[language] = policy
        try:
            word_choice = scan_text(sample.satisfying.text, language, policy)
        except WordChoiceError as error:
            raise CaseSampleError(
                error.code, f"{case.case_id}:{sample.sample_id}:satisfying", error.detail
            ) from error
        for violation in word_choice.violations:
            violations.append(
                Violation(
                    "SAMPLE_WORD_CHOICE_VIOLATION",
                    case.case_id,
                    sample.sample_id,
                    "satisfying",
                    f"{violation.word!r} is not admitted in {language!r} prose: {violation.detail}",
                )
            )

    return violations, mechanical_checks, preserved


def gate(core: Path) -> Report:
    """Check every contrastive control below *core* and return the measured report."""

    try:
        cases = validate_case_directory(core / "cases")
    except CaseValidationError as error:
        raise CaseSampleError(error.code, error.source, error.detail) from error

    violations: list[Violation] = []
    policy_cache: dict[str, Policy] = {}
    languages: set[str] = set()
    sample_count = 0
    held_out = 0
    mechanical_checks = 0
    preserved_terms = 0
    cases_with_samples = 0

    for case in cases:
        if not case.samples:
            continue
        cases_with_samples += 1
        case_languages = {sample.language for sample in case.samples}
        if len(case_languages) < REQUIRED_LANGUAGE_COUNT:
            violations.append(
                Violation(
                    "SAMPLE_LANGUAGE_COVERAGE",
                    case.case_id,
                    "-",
                    "case",
                    f"pairs cover {len(case_languages)} language(s) "
                    f"({', '.join(sorted(case_languages))}); at least "
                    f"{REQUIRED_LANGUAGE_COUNT} are required so the control is not one language's "
                    "accident",
                )
            )
        if not any(sample.held_out for sample in case.samples):
            violations.append(
                Violation(
                    "SAMPLE_HELD_OUT_MISSING",
                    case.case_id,
                    "-",
                    "case",
                    "no pair is marked held out, so every pair may be the paragraph the invariant "
                    "was extracted from",
                )
            )
        for sample in case.samples:
            try:
                sample_violations, checks, preserved = _check_sample(
                    case, sample, policy_cache, core
                )
            except WordChoiceError as error:
                raise CaseSampleError(
                    error.code, f"{case.case_id}:{sample.sample_id}", error.detail
                ) from error
            violations.extend(sample_violations)
            mechanical_checks += checks
            preserved_terms += preserved
            sample_count += 1
            languages.add(sample.language)
            if sample.held_out:
                held_out += 1

    if cases_with_samples == 0:
        raise CaseSampleError(
            "SAMPLES_MISSING",
            str(core),
            "no case below this core carries a contrastive pair, so there is nothing to check",
        )

    return Report(
        core=core.name,
        cases_with_samples=cases_with_samples,
        samples=sample_count,
        held_out_samples=held_out,
        languages=tuple(sorted(languages)),
        mechanical_checks=mechanical_checks,
        preserved_terms=preserved_terms,
        violations=tuple(violations),
    )


def _core_path(value: str) -> Path:
    candidate = Path(value)
    if candidate.exists() or candidate.is_absolute():
        return candidate
    return Path("cores") / value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "core",
        nargs="?",
        default="cores/developer-writer",
        help="core directory or core name below cores/",
    )
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)

    try:
        report = gate(_core_path(args.core))
    except CaseSampleError as error:
        print(error, file=sys.stderr)
        return 1

    if args.format == "json":
        print(json.dumps(report.as_json(), ensure_ascii=False, indent=2))
    elif report.violations:
        for violation in report.violations:
            print(violation.format(), file=sys.stderr)
        print(f"summary: {report.summary()}", file=sys.stderr)
    else:
        print(f"OK: contrastive controls hold: {report.summary()}")
    return 1 if report.violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
