#!/usr/bin/env python3
"""Launch bounded whole-document judge slices from builder-produced prompts.

The planner is intentionally strict: it enumerates the exact prompt names
produced by ``build-judge-prompt`` and validates every selected prompt before
starting any model process. A missing or misnamed slice therefore cannot turn
into an empty-prompt judge attempt.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

if __package__ in {None, ""}:
    # Executed as a script: resolve the sibling guard next to this file, or the
    # repository package from the working directory the launcher runs in.
    sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path.cwd())]
    try:
        from quote_guard import MAX_QUOTE_REASKS, attempt_path, run_guarded
    except ModuleNotFoundError:
        from tools.quote_guard import MAX_QUOTE_REASKS, attempt_path, run_guarded
else:
    from tools.quote_guard import MAX_QUOTE_REASKS, attempt_path, run_guarded


EXPECTED_INSTANCE_SUFFIXES = ("a", "b")


QUOTE_GUARD_FAILURES = {"divergent", "exhausted"}


class LaunchPlanError(ValueError):
    """Raised when builder output does not form a complete launch plan."""


@dataclass(frozen=True)
class JudgeJob:
    label: str
    prompt: Path
    output: Path
    log: Path
    schema: Path


DEFAULT_SCHEMA_DIR = Path(__file__).resolve().parent / "schemas"
DOCUMENT_SCHEMA = DEFAULT_SCHEMA_DIR / "judge-document.schema.json"
INSTANCE_SCHEMA = DEFAULT_SCHEMA_DIR / "judge-instance.schema.json"


def _instance_ids_from_prompt(prompt_text: str) -> tuple[str, ...]:
    """Read the builder-declared instance IDs for a strict object-key schema."""

    declared = re.findall(r'"instance_ids"\s*:\s*\[(.*?)\]', prompt_text, flags=re.DOTALL)
    candidates: list[str] = []
    for block in declared:
        candidates.extend(re.findall(r'"([^"\\]+)"', block))
    if not candidates:
        candidates.extend(
            value
            for value in re.findall(r'"instance_id"\s*:\s*"([^"\\]+)"', prompt_text)
            if value != "copy the map key exactly"
        )
    return tuple(dict.fromkeys(candidates))


def _instance_schema_for_prompt(root: Path, label: str, prompt: Path) -> Path:
    """Materialize a strict schema whose object keys are the selected IDs."""

    prompt_text = prompt.read_text(encoding="utf-8")
    instance_ids = _instance_ids_from_prompt(prompt_text)
    if not instance_ids:
        return INSTANCE_SCHEMA
    document_schema = json.loads(DOCUMENT_SCHEMA.read_text(encoding="utf-8"))
    definitions = copy.deepcopy(document_schema["$defs"])
    instance_value = {
        "type": "object",
        "additionalProperties": False,
        "required": [
            "instance_id",
            "source_document_sha256",
            "output_sha256",
            "seeded_defect",
            "anchors",
            "useful_content",
            "category_checks",
            "introduced_defects",
            "readable",
            "rationale",
        ],
        "properties": {
            "instance_id": {"type": "string", "minLength": 1},
            "source_document_sha256": {"type": "string", "minLength": 1},
            "output_sha256": {"type": "string", "minLength": 1},
            "seeded_defect": {"type": "string", "enum": ["removed", "survivor", "unresolved"]},
            "anchors": {"type": "array", "items": {"$ref": "#/$defs/ledger_item"}},
            "useful_content": {"type": "array", "items": {"$ref": "#/$defs/ledger_item"}},
            "category_checks": {"type": "array", "items": {"$ref": "#/$defs/category_check"}},
            "introduced_defects": {"type": "array", "items": {"$ref": "#/$defs/introduced_defect"}},
            "readable": {"type": "boolean"},
            "rationale": {"type": "string", "minLength": 1},
        },
    }
    definitions["instance_value"] = instance_value
    schema = {
        "$schema": document_schema["$schema"],
        "title": "Whole-document instance judge slice",
        "type": "object",
        "additionalProperties": False,
        "required": ["document", "instances"],
        "properties": {
            "document": {"type": "null"},
            "instances": {
                "type": "object",
                "additionalProperties": False,
                "required": list(instance_ids),
                "properties": {instance_id: {"$ref": "#/$defs/instance_value"} for instance_id in instance_ids},
            },
        },
        "$defs": definitions,
    }
    destination = root / "final-series" / "judge-schemas" / f"{label}.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if destination.exists() and destination.read_text(encoding="utf-8") != rendered:
        raise LaunchPlanError(f"refusing to change existing judge schema: {destination}")
    if not destination.exists():
        destination.write_text(rendered, encoding="utf-8")
    return destination


def _required_prompt(path: Path) -> None:
    if not path.is_file():
        raise LaunchPlanError(f"missing judge prompt: {path}")
    if not path.read_text(encoding="utf-8").strip():
        raise LaunchPlanError(f"empty judge prompt: {path}")


def collect_jobs(
    root: Path,
    runs: tuple[str, ...],
    kind: str,
    instance_suffixes: tuple[str, ...] | None = None,
    document_suffixes: tuple[str, ...] | None = None,
) -> tuple[JudgeJob, ...]:
    """Enumerate and validate all selected builder-produced prompt paths."""

    prompt_dir = root / "final-series" / "judge-prompts"
    raw_dir = root / "final-series" / "judge-raw"
    log_dir = root / "final-series" / "judge-logs"
    jobs: list[JudgeJob] = []
    for run in runs:
        if kind in {"document", "all"}:
            suffixes = document_suffixes or (None,)
            if any(suffix is not None and not suffix for suffix in suffixes):
                raise LaunchPlanError("document suffix plan must contain non-empty suffixes")
            expected = tuple(
                prompt_dir / (f"document-{run}.txt" if suffix is None else f"document-{run}-{suffix}.txt")
                for suffix in suffixes
            )
            actual = tuple(sorted(prompt_dir.glob(f"document-{run}*.txt")))
            if tuple(path.name for path in actual) != tuple(expected_path.name for expected_path in expected):
                names = ", ".join(path.name for path in actual) or "<none>"
                raise LaunchPlanError(
                    f"document judge prompt set for {run} must be exactly "
                    f"{', '.join(path.name for path in expected)}; found {names}"
                )
            for prompt in expected:
                _required_prompt(prompt)
                label = prompt.stem
                jobs.append(
                    JudgeJob(
                        label,
                        prompt,
                        raw_dir / f"{label}.json",
                        log_dir / f"{label}.log",
                        DOCUMENT_SCHEMA,
                    )
                )
        if kind in {"instances", "all"}:
            suffixes = instance_suffixes or EXPECTED_INSTANCE_SUFFIXES
            if not suffixes or len(set(suffixes)) != len(suffixes):
                raise LaunchPlanError("instance suffix plan must contain unique non-empty suffixes")
            expected = tuple(prompt_dir / f"instances-{run}-{suffix}.txt" for suffix in suffixes)
            actual = tuple(sorted(prompt_dir.glob(f"instances-{run}-*.txt")))
            if tuple(path.name for path in actual) != tuple(path.name for path in expected):
                names = ", ".join(path.name for path in actual) or "<none>"
                raise LaunchPlanError(
                    f"instance judge prompt set for {run} must be exactly "
                    f"{', '.join(path.name for path in expected)}; found {names}"
                )
            for prompt in expected:
                _required_prompt(prompt)
                stem = prompt.stem
                schema = _instance_schema_for_prompt(root, stem, prompt)
                jobs.append(
                    JudgeJob(
                        f"{stem}",
                        prompt,
                        raw_dir / f"{stem}.json",
                        log_dir / f"{stem}.log",
                        schema,
                    )
                )
    return tuple(jobs)


def _launch(
    job, *, executable: str, model: str, timeout: float, max_reasks: int = MAX_QUOTE_REASKS
) -> dict[str, object]:
    job.output.parent.mkdir(parents=True, exist_ok=True)
    job.log.parent.mkdir(parents=True, exist_ok=True)
    if job.output.exists():
        raise LaunchPlanError(f"refusing to overwrite judge output: {job.output}")
    prompt_text = job.prompt.read_text(encoding="utf-8")

    def call(attempt_prompt: str, destination: Path) -> dict[str, object]:
        command = [
            executable,
            "exec",
            "--ephemeral",
            "-c",
            'model_reasoning_effort="medium"',
            "--skip-git-repo-check",
            "--model",
            model,
            "--sandbox",
            "read-only",
            "--output-schema",
            str(job.schema),
            "--output-last-message",
            str(destination),
        ]
        try:
            result = subprocess.run(
                command,
                input=attempt_prompt,
                capture_output=True,
                text=True,
                check=False,
                timeout=timeout,
            )
            timed_out = False
            exit_code = result.returncode
            log_text = result.stdout + result.stderr
        except subprocess.TimeoutExpired as error:
            timed_out = True
            exit_code = 124
            log_text = (error.stdout or "") + (error.stderr or "")
        log = job.log if destination == attempt_path(job.output, 1) else destination.with_suffix(".log")
        log.write_text(log_text, encoding="utf-8")
        return {"exit_code": exit_code, "timed_out": timed_out, "log": str(log)}

    try:
        guard = run_guarded(prompt_text, job.output, call, max_reasks=max_reasks)
    except FileExistsError as error:
        raise LaunchPlanError(str(error)) from error
    first = guard["attempts"][0]
    return {
        "label": job.label,
        "prompt": str(job.prompt),
        "output": str(job.output),
        "log": str(job.log),
        "exit_code": first["exit_code"],
        "timed_out": first["timed_out"],
        "quote_guard": {"status": guard["status"], "reasks": guard["reasks"], "promoted_attempt": guard["promoted_attempt"]},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--runs", nargs="+", required=True)
    parser.add_argument("--kind", choices=("document", "instances", "all"), default="all")
    parser.add_argument(
        "--instance-suffix",
        dest="instance_suffixes",
        action="append",
        help="exact instance prompt suffix; repeat for a bounded batch plan (default: a,b)",
    )
    parser.add_argument(
        "--document-suffix",
        dest="document_suffixes",
        action="append",
        help="exact document prompt suffix; repeat for a bounded document plan (default: unsuffixed)",
    )
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--executable", default="codex")
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument(
        "--max-quote-reasks",
        type=int,
        default=MAX_QUOTE_REASKS,
        choices=range(MAX_QUOTE_REASKS + 1),
        help=f"bounded quote-fidelity re-asks per slice (0..{MAX_QUOTE_REASKS}, default {MAX_QUOTE_REASKS})",
    )
    parser.add_argument("--plan-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        jobs = collect_jobs(
            args.root.resolve(),
            tuple(args.runs),
            args.kind,
            tuple(args.instance_suffixes) if args.instance_suffixes else None,
            tuple(args.document_suffixes) if args.document_suffixes else None,
        )
        if args.plan_only:
            print(
                json.dumps(
                    [
                        {
                            "label": job.label,
                            "prompt": str(job.prompt),
                            "output": str(job.output),
                            "log": str(job.log),
                        }
                        for job in jobs
                    ],
                    sort_keys=True,
                )
            )
            return 0
        existing = [str(job.output) for job in jobs if job.output.exists()]
        if existing:
            raise LaunchPlanError("refusing to overwrite judge outputs: " + ", ".join(existing))
        results: list[dict[str, object]] = []
        with ThreadPoolExecutor(max_workers=len(jobs)) as executor:
            futures = {
                executor.submit(
                    _launch,
                    job,
                    executable=args.executable,
                    model=args.model,
                    timeout=args.timeout,
                    max_reasks=args.max_quote_reasks,
                ): job
                for job in jobs
            }
            for future in as_completed(futures):
                results.append(future.result())
        results.sort(key=lambda item: str(item["label"]))
        print(json.dumps(results, sort_keys=True))
        return 0 if all(item["exit_code"] == 0 and item["quote_guard"]["status"] not in QUOTE_GUARD_FAILURES for item in results) else 1
    except (LaunchPlanError, OSError, UnicodeError) as error:
        print(f"JUDGE_LAUNCH_REFUSED: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
