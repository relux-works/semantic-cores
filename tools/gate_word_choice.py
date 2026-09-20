#!/usr/bin/env python3
"""Fail closed when prose in a target language keeps gratuitous foreign words.

The gate reads one Markdown text, drops everything that is not prose (front
matter, fenced and inline code, URLs, link destinations, HTML comments and
tags, blockquoted quotations), and inspects every remaining word written in a
script other than the target language's script.  A foreign word is admitted
only when it is a canonical term listed for that language in the core's
``word-choice.json``, a listed proper name matched exactly as listed, or an
identifier by shape; every other foreign word is a violation.  A listed term
or name that is not letters only (``Wi-Fi``, ``C#``, ``.NET``, ``Objective-C``)
is matched whole in the prose before tokenisation, so a listed exemption is
never silently ignored.  A text whose prose is not dominated by the target
script, or whose code fence is never closed, is refused, so neither a wrong
``--language`` nor a stray fence can report a clean result.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


# The script each supported target language is written in.  The name is the
# first word of the Unicode character name, which is how letters are classified
# below without any third-party dependency.
LANGUAGE_SCRIPTS: dict[str, str] = {
    "en": "LATIN",
    "ru": "CYRILLIC",
    "uk": "CYRILLIC",
    "hy": "ARMENIAN",
    "ka": "GEORGIAN",
}

POLICY_FILE_NAME = "word-choice.json"

# A word that carries one of these is a named identifier by shape: an option,
# an issue number, a mention, a symbol.  A digit or an inner capital is the same
# claim.  The joiners "/", "+" and "." are weaker: two plain words joined by one
# of them (review/rewrite, evidence+review, review.rewrite) are prose, so such a
# token is an identifier only when a part is not plain letters (a path with a
# hyphen, digit or underscore) or when its last part has file-extension shape.
# Punctuation around a word is never a claim: a "_" that does not sit between
# two letters or digits is Markdown emphasis (_evidence_, evidence-_review_),
# so it is removed before any shape check and only an inner "_" counts.
_IDENTIFIER_MARKERS = frozenset("_#@")
_IDENTIFIER_JOINERS = frozenset("./+")
_IDENTIFIER_JOINER_RE = re.compile(r"[./+]")
_EXTENSION_MAX_LENGTH = 4
_WORD_RE = re.compile(r"[\w'’.\-/#@+]+")
_WORD_STRIP = ".'’-/#@+"
_APOSTROPHE_RE = re.compile(r"['’]")
# A hyphen or an inner "_" next to a target-script part joins words, not an
# identifier (runtime-контекст, evidence_логи).
_COMPOUND_SPLIT_RE = re.compile(r"[-_]")
# A policy entry is matched in prose either as one judged piece (letters only)
# or as a whole masked before tokenisation, so it may hold only what a prose
# token can hold: letters, digits, single spaces and the word punctuation above.
_POLICY_ENTRY_RE = re.compile(r"[\w'’.\-/#@+]+(?: [\w'’.\-/#@+]+)*")
# Front matter is a leading "---" block whose first line is a "key:" mapping;
# a leading "---" followed by anything else is a thematic break above prose.
_FRONT_MATTER_RE = re.compile(
    r"\A---[ \t]*\n(?=[A-Za-z_][\w.-]*:(?:[ \t]|$)).*?\n---[ \t]*\n", re.DOTALL | re.MULTILINE
)
_FENCE_RE = re.compile(r"^[ \t]{0,3}(```|~~~)")
_BLOCKQUOTE_RE = re.compile(r"^[ \t]{0,3}>")
_INLINE_CODE_RE = re.compile(r"(`+)(?!`)(.+?)(?<!`)\1(?!`)")
_URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>()\[\]]+")
# A link destination has no whitespace unless it is bracketed by "<...>"; an
# optional quoted title may follow it.  "](evidence review)" is not a link.
_LINK_DESTINATION_RE = re.compile(
    r"\]\((?:<[^<>\n]*>|[^\s()]*)(?:[ \t]+(?:\"[^\"\n]*\"|'[^'\n]*'|\([^()\n]*\)))?[ \t]*\)"
)
_AUTOLINK_RE = re.compile(r"<[^<>\s]+@[^<>\s]+>|<[A-Za-z][A-Za-z0-9+.-]*:[^<>\s]*>")
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
# An HTML tag is a tag name followed only by attributes (bare or with a quoted or
# unquoted value); a "<...>" run holding other prose is not a tag.
_HTML_TAG_RE = re.compile(
    r"</?[A-Za-z][A-Za-z0-9-]*"
    r"(?:\s+[A-Za-z_:][\w.:-]*(?:\s*=\s*(?:\"[^\"\n]*\"|'[^'\n]*'|[^\s\"'=<>`]+))?)*"
    r"\s*/?>"
)


class WordChoiceError(ValueError):
    """A named, fail-closed gate failure that is not a text violation."""

    def __init__(self, code: str, source: str, detail: str) -> None:
        self.code = code
        self.source = source
        self.detail = detail
        super().__init__(f"{code}: {source}: {detail}")


@dataclass(frozen=True)
class Policy:
    """Exemptions split by how they are matched.

    ``names`` and ``canonical_words`` are letters-only entries looked up piece
    by piece after tokenisation; ``masks`` holds every other entry — a phrase,
    or a term with punctuation or a digit (``pull request``, ``Wi-Fi``, ``C#``,
    ``.NET``, ``Objective-C``) — paired with its kind (``"canonical"`` or
    ``"name"``), longest first, blanked whole from the prose before
    tokenisation, because the tokeniser would split it into pieces that can
    never match.
    """

    names: frozenset[str]
    canonical_words: frozenset[str]
    masks: tuple[tuple[str, str], ...]


def _is_masked(entry: str) -> bool:
    """True when a policy entry must be matched whole before tokenisation."""

    return not entry.isalpha()


@dataclass(frozen=True)
class Violation:
    code: str
    line: int
    column: int
    word: str
    detail: str

    def format(self, source: Path) -> str:
        return f"{self.code}: {source}:{self.line}:{self.column}: {self.detail}"


@dataclass(frozen=True)
class Report:
    language: str
    script: str
    target_letters: int
    total_letters: int
    foreign_words: int
    canonical: int
    names: int
    identifiers: int
    violations: tuple[Violation, ...]

    def summary(self) -> str:
        return (
            f"target={self.language} script={self.script}; "
            f"letters {self.target_letters}/{self.total_letters} in target script; "
            f"foreign words {self.foreign_words}: canonical {self.canonical}, "
            f"names {self.names}, identifiers {self.identifiers}, "
            f"violations {len(self.violations)}"
        )

    def as_json(self) -> dict[str, Any]:
        return {
            "language": self.language,
            "script": self.script,
            "target_letters": self.target_letters,
            "total_letters": self.total_letters,
            "foreign_words": self.foreign_words,
            "canonical": self.canonical,
            "names": self.names,
            "identifiers": self.identifiers,
            "violation_count": len(self.violations),
            "violations": [
                {
                    "code": violation.code,
                    "line": violation.line,
                    "column": violation.column,
                    "word": violation.word,
                    "detail": violation.detail,
                }
                for violation in self.violations
            ],
        }


def _script_of(character: str) -> str | None:
    if not character.isalpha():
        return None
    try:
        return unicodedata.name(character).split()[0]
    except ValueError:
        return None


def _letters_by_script(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for character in text:
        script = _script_of(character)
        if script is not None:
            counts[script] = counts.get(script, 0) + 1
    return counts


def _string_list(value: object, source: str, location: str) -> list[str]:
    if not isinstance(value, list):
        raise WordChoiceError("POLICY_INVALID", source, f"{location} must be an array of strings")
    entries: list[str] = []
    seen: set[str] = set()
    for index, entry in enumerate(value):
        if not isinstance(entry, str) or not entry.strip() or entry != entry.strip():
            raise WordChoiceError(
                "POLICY_INVALID", source, f"{location}[{index}] must be a trimmed non-empty string"
            )
        if _POLICY_ENTRY_RE.fullmatch(entry) is None:
            raise WordChoiceError(
                "POLICY_INVALID",
                source,
                f"{location}[{index}] entry {entry!r} contains characters the gate cannot match "
                "in prose; use letters, digits, single spaces and .'’-/#@+ only",
            )
        folded = entry.casefold()
        if folded in seen:
            raise WordChoiceError(
                "POLICY_INVALID", source, f"{location}[{index}] duplicates {entry!r}"
            )
        seen.add(folded)
        entries.append(entry)
    return entries


def load_policy(policy_path: Path, language: str) -> Policy:
    """Load the core's word-choice policy for one target language, fail closed."""

    source = str(policy_path)
    try:
        document = json.loads(policy_path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise WordChoiceError("POLICY_MISSING", source, "word-choice policy does not exist") from error
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise WordChoiceError("POLICY_INVALID", source, str(error)) from error

    if not isinstance(document, dict):
        raise WordChoiceError("POLICY_INVALID", source, "top-level JSON value must be an object")
    missing = sorted({"names", "languages"} - document.keys())
    if missing:
        raise WordChoiceError(
            "POLICY_INVALID", source, f"missing required field(s): {', '.join(missing)}"
        )
    names = _string_list(document["names"], source, "$.names")
    languages = document["languages"]
    if not isinstance(languages, dict):
        raise WordChoiceError("POLICY_INVALID", source, "$.languages must be an object")
    section = languages.get(language)
    if section is None:
        raise WordChoiceError(
            "LANGUAGE_NOT_IN_POLICY",
            source,
            f"policy has no section for target language {language!r}; add one before gating",
        )
    if not isinstance(section, dict) or "canonical" not in section:
        raise WordChoiceError(
            "POLICY_INVALID", source, f"$.languages.{language} must be an object with a canonical array"
        )
    canonical = _string_list(section["canonical"], source, f"$.languages.{language}.canonical")

    # Names are language-independent and matched exactly as listed, so only a
    # canonical term is bound to the target script: a term written in that
    # script would exempt native words.
    target_script = LANGUAGE_SCRIPTS[language]
    for name in names:
        if not _letters_by_script(name):
            raise WordChoiceError(
                "POLICY_INVALID", source, f"$.names entry {name!r} contains no letters"
            )
    for term in canonical:
        scripts = _letters_by_script(term)
        location = f"$.languages.{language}.canonical"
        if not scripts:
            raise WordChoiceError(
                "POLICY_INVALID", source, f"{location} entry {term!r} contains no letters"
            )
        if target_script in scripts:
            raise WordChoiceError(
                "POLICY_INVALID",
                source,
                f"{location} entry {term!r} is written in the target script and "
                "cannot be a foreign-word exemption",
            )

    masks = [(term, "canonical") for term in canonical if _is_masked(term)]
    masks += [(name, "name") for name in names if _is_masked(name)]
    return Policy(
        names=frozenset(name for name in names if not _is_masked(name)),
        canonical_words=frozenset(
            term.casefold() for term in canonical if not _is_masked(term)
        ),
        masks=tuple(sorted(masks, key=lambda mask: len(mask[0]), reverse=True)),
    )


def _blank(match: re.Match[str]) -> str:
    """Replace a match with spaces so that later line/column positions hold."""

    return re.sub(r"[^\n]", " ", match.group(0))


def extract_prose(text: str) -> str:
    """Return *text* with every non-prose region replaced by whitespace."""

    text = _FRONT_MATTER_RE.sub(_blank, text)

    lines = text.split("\n")
    in_fence = None
    fence_line = 0
    for index, line in enumerate(lines):
        fence = _FENCE_RE.match(line)
        if in_fence is None:
            if fence is not None:
                in_fence = fence.group(1)
                fence_line = index + 1
                lines[index] = ""
            elif _BLOCKQUOTE_RE.match(line):
                lines[index] = ""
        else:
            lines[index] = ""
            if fence is not None and fence.group(1) == in_fence:
                in_fence = None
    # An open fence at EOF would blank the rest of the file; that is a text the
    # gate cannot judge, not a text with nothing to judge.
    if in_fence is not None:
        raise WordChoiceError(
            "FENCE_UNCLOSED",
            "<text>",
            f"code fence {in_fence} opened on line {fence_line} is never closed, so the "
            "prose after it cannot be judged",
        )
    text = "\n".join(lines)

    text = _INLINE_CODE_RE.sub(_blank, text)
    text = _URL_RE.sub(_blank, text)
    text = _LINK_DESTINATION_RE.sub(_blank, text)
    text = _AUTOLINK_RE.sub(_blank, text)
    text = _HTML_COMMENT_RE.sub(_blank, text)
    text = _HTML_TAG_RE.sub(_blank, text)
    return text


def _mask_listed(text: str, masks: tuple[tuple[str, str], ...]) -> tuple[str, int, int]:
    """Blank every masked policy entry matched whole; return canonical and name hits.

    A canonical term is matched case-insensitively, a name exactly as listed;
    both need a non-word character (or the text edge) on each side, so ``Wi``
    alone, ``e-mailing`` and ``wi-fi`` as a name are not admitted.
    """

    canonical_hits = 0
    name_hits = 0
    for entry, kind in masks:
        flags = re.IGNORECASE if kind == "canonical" else 0
        pattern = re.compile(r"(?<!\w)" + re.escape(entry) + r"(?!\w)", flags)
        text, count = pattern.subn(_blank, text)
        if kind == "canonical":
            canonical_hits += count
        else:
            name_hits += count
    return text, canonical_hits, name_hits


def _location(text: str, index: int) -> tuple[int, int]:
    line = text.count("\n", 0, index) + 1
    previous_newline = text.rfind("\n", 0, index)
    return line, index - previous_newline


def _is_camel_case(part: str) -> bool:
    return any(character.islower() for character in part) and any(
        character.isupper() for character in part[1:]
    )


@dataclass(frozen=True)
class Segment:
    """One judged piece of a token: its text, offset in the token, and claim."""

    text: str
    offset: int
    identifier: bool


def _joined_segments(word: str) -> list[Segment]:
    """Split a hyphen-free-or-foreign token by its "/", "+" and "." joiners.

    The whole token is one identifier when it carries a digit or an identifier
    marker, when a joined part is not plain letters, or when its last "."-part
    has file-extension shape — short lowercase Latin letters (``SKILL.md``,
    ``e.g.``), never a target-script word (``evidence.логи``); a token joined
    only from plain words is judged part by part; a token without joiners is
    one word.
    """

    if any(character.isdigit() or character in _IDENTIFIER_MARKERS for character in word):
        return [Segment(word, 0, True)]
    if not any(character in _IDENTIFIER_JOINERS for character in word):
        return [Segment(word, 0, False)]
    parts = _IDENTIFIER_JOINER_RE.split(word)
    if not all(part.isalpha() for part in parts):
        return [Segment(word, 0, True)]
    if "." in word:
        last = parts[-1]
        if len(last) <= _EXTENSION_MAX_LENGTH and last.islower() and last.isascii():
            return [Segment(word, 0, True)]
    segments: list[Segment] = []
    position = 0
    for part in parts:
        segments.append(Segment(part, position, False))
        position += len(part) + 1
    return segments


def _is_inner_underscore(word: str, index: int) -> bool:
    """True when the "_" run around *index* has a letter or digit on both sides."""

    left = index - 1
    while left >= 0 and word[left] == "_":
        left -= 1
    right = index + 1
    while right < len(word) and word[right] == "_":
        right += 1
    return left >= 0 and right < len(word) and word[left].isalnum() and word[right].isalnum()


def _strip_emphasis(word: str) -> tuple[str, list[int]]:
    """Drop every "_" that is not inner; return the cleaned word and an index map.

    ``index_map[i]`` is the offset in *word* of ``cleaned[i]``, so a location
    computed on the cleaned word maps back to the text.
    """

    index_map = [
        index
        for index, character in enumerate(word)
        if character != "_" or _is_inner_underscore(word, index)
    ]
    return "".join(word[index] for index in index_map), index_map


def _segments(word: str, target_script: str) -> list[Segment]:
    """Split one emphasis-free token into the segments to judge.

    A hyphen or underscore compound with a target-script part
    (``runtime-контекст``, ``review/rewrite-обработчика``, ``evidence_логи``)
    is a compound of words whatever its foreign half looks like, so every part
    is judged on its own through the joiner rule; a token without such a part
    keeps the joiner rule as a whole, which is what lets
    ``cores/developer-writer`` stay a path and ``n_prompts`` an identifier.
    """

    compound_parts = _COMPOUND_SPLIT_RE.split(word)
    if len(compound_parts) > 1 and any(
        target_script in _letters_by_script(part) for part in compound_parts
    ):
        segments: list[Segment] = []
        position = 0
        for part in compound_parts:
            for segment in _joined_segments(part):
                segments.append(Segment(segment.text, position + segment.offset, segment.identifier))
            position += len(part) + 1
        return segments
    return _joined_segments(word)


def _judged_pieces(segment: str) -> list[tuple[str, int]]:
    """Split a word segment on hyphens and apostrophes into (piece, offset).

    Every apostrophe part is a word of its own (``API'evidence`` is two words),
    except a single letter after the apostrophe (``'s``, ``'t``), which is a
    clitic of the word before it and is not judged.
    """

    pieces: list[tuple[str, int]] = []
    offset = 0
    for hyphen_part in segment.split("-"):
        part_offset = offset
        for index, piece in enumerate(_APOSTROPHE_RE.split(hyphen_part)):
            if index == 0 or len(piece) > 1:
                pieces.append((piece, part_offset))
            part_offset += len(piece) + 1
        offset += len(hyphen_part) + 1
    return pieces


def _foreign_runs(piece: str, target_script: str) -> list[tuple[str, int]]:
    """Split one piece into maximal same-script letter runs; return the foreign ones.

    A mixed-script piece is judged by its foreign runs, so ``APIом`` is judged
    as ``API`` and ``evidenceЛоги`` as ``evidence``; a target-script capital
    inside a foreign word is never a camel-case identifier claim.
    """

    runs: list[tuple[str, int]] = []
    start = 0
    while start < len(piece):
        script = _script_of(piece[start])
        end = start + 1
        while end < len(piece) and _script_of(piece[end]) == script:
            end += 1
        if script is not None and script != target_script:
            runs.append((piece[start:end], start))
        start = end
    return runs


def scan_text(text: str, language: str, policy: Policy) -> Report:
    """Scan one text against *policy* and return the measured report."""

    target_script = LANGUAGE_SCRIPTS[language]
    prose = extract_prose(text)
    letters = _letters_by_script(prose)
    total_letters = sum(letters.values())
    target_letters = letters.get(target_script, 0)
    if total_letters == 0:
        raise WordChoiceError("PROSE_EMPTY", "<text>", "no prose letters remain after stripping code, links, and quotations")
    if target_letters * 2 <= total_letters:
        raise WordChoiceError(
            "TARGET_SCRIPT_NOT_DOMINANT",
            "<text>",
            f"only {target_letters}/{total_letters} prose letters are {target_script}; "
            f"the text is not written in {language!r}, so its foreign words cannot be judged",
        )

    masked, canonical, names = _mask_listed(prose, policy.masks)

    foreign_words = canonical + names
    identifiers = 0
    violations: list[Violation] = []

    for match in _WORD_RE.finditer(masked):
        raw = match.group(0)
        stripped = raw.strip(_WORD_STRIP)
        if not stripped:
            continue
        offset = match.start() + raw.index(stripped)
        scripts = _letters_by_script(stripped)
        if not scripts or set(scripts) == {target_script}:
            continue
        cleaned, index_map = _strip_emphasis(stripped)
        for segment in _segments(cleaned, target_script):
            if segment.identifier:
                foreign_words += 1
                identifiers += 1
                continue
            for piece, piece_offset in _judged_pieces(segment.text):
                for part, run_offset in _foreign_runs(piece, target_script):
                    foreign_words += 1
                    folded = part.casefold()
                    if folded in policy.canonical_words:
                        canonical += 1
                    elif part in policy.names:
                        names += 1
                    elif _is_camel_case(part):
                        identifiers += 1
                    else:
                        line, column = _location(
                            masked,
                            offset + index_map[segment.offset + piece_offset + run_offset],
                        )
                        violations.append(
                            Violation(
                                "FOREIGN_WORD_NOT_CANONICAL",
                                line,
                                column,
                                part,
                                f"{part!r} is not a canonical {language} term, a listed name, "
                                f"an identifier, or a blockquoted quotation; use the "
                                f"target-language term or review it into {POLICY_FILE_NAME}",
                            )
                        )

    return Report(
        language=language,
        script=target_script,
        target_letters=target_letters,
        total_letters=total_letters,
        foreign_words=foreign_words,
        canonical=canonical,
        names=names,
        identifiers=identifiers,
        violations=tuple(violations),
    )


def _core_path(value: str) -> Path:
    candidate = Path(value)
    if candidate.exists() or candidate.is_absolute():
        return candidate
    return Path("cores") / value


def gate(text_path: Path, language: str, core: Path) -> Report:
    """Read one text and scan it against the core's word-choice policy."""

    if language not in LANGUAGE_SCRIPTS:
        supported = ", ".join(sorted(LANGUAGE_SCRIPTS))
        raise WordChoiceError(
            "LANGUAGE_UNSUPPORTED", language, f"target language must be one of: {supported}"
        )
    policy = load_policy(core / POLICY_FILE_NAME, language)
    try:
        text = text_path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise WordChoiceError("TEXT_MISSING", str(text_path), "text file does not exist") from error
    except (OSError, UnicodeDecodeError) as error:
        raise WordChoiceError("TEXT_READ_ERROR", str(text_path), str(error)) from error
    try:
        return scan_text(text, language, policy)
    except WordChoiceError as error:
        raise WordChoiceError(error.code, str(text_path), error.detail) from error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("text", type=Path, help="Markdown text to gate")
    parser.add_argument(
        "--language",
        required=True,
        help="target language of the text: " + ", ".join(sorted(LANGUAGE_SCRIPTS)),
    )
    parser.add_argument(
        "--core",
        default="cores/developer-writer",
        help="core directory or core name below cores/ that holds word-choice.json",
    )
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)

    try:
        report = gate(args.text, args.language, _core_path(args.core))
    except WordChoiceError as error:
        print(error, file=sys.stderr)
        return 1

    if args.format == "json":
        print(json.dumps(report.as_json(), ensure_ascii=False, indent=2))
    elif report.violations:
        for violation in report.violations:
            print(violation.format(args.text), file=sys.stderr)
        print(f"summary: {report.summary()}", file=sys.stderr)
    else:
        print(f"OK: word choice clean: {args.text} ({report.summary()})")
    return 1 if report.violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
