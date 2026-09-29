#!/usr/bin/env python3
"""Launch exact source-fact counterpart batches without overwriting attempts."""

from __future__ import annotations

import argparse
import json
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


QUOTE_GUARD_FAILURES = {"divergent", "exhausted"}


class LaunchPlanError(ValueError):
    """Raised when the declared counterpart batch plan is incomplete."""


@dataclass(frozen=True)
class CounterpartJob:
    label: str
    prompt: Path
    output: Path
    log: Path
    schema: Path


COUNTERPART_SCHEMA = Path(__file__).resolve().parent / "schemas" / "counterpart-audit.schema.json"


def _required_prompt(path: Path) -> None:
    if not path.is_file():
        raise LaunchPlanError(f"missing counterpart prompt: {path}")
    if not path.read_text(encoding="utf-8").strip():
        raise LaunchPlanError(f"empty counterpart prompt: {path}")


def collect_jobs(root: Path, runs: tuple[str, ...], batch_suffixes: dict[str, tuple[str, ...]]) -> tuple[CounterpartJob, ...]:
    """Enumerate exactly the builder-produced fact batches for each run."""

    prompt_dir = root / "counterpart-prompts"
    raw_dir = root / "counterpart-raw"
    log_dir = root / "counterpart-logs"
    jobs: list[CounterpartJob] = []
    for run in runs:
        suffixes = batch_suffixes.get(run)
        if not suffixes or len(set(suffixes)) != len(suffixes):
            raise LaunchPlanError(f"run {run} needs a non-empty unique batch suffix plan")
        expected = tuple(prompt_dir / f"run-{run}-batch-{suffix}.txt" for suffix in suffixes)
        actual = tuple(sorted(prompt_dir.glob(f"run-{run}-batch-*.txt")))
        if tuple(path.name for path in actual) != tuple(path.name for path in expected):
            names = ", ".join(path.name for path in actual) or "<none>"
            raise LaunchPlanError(
                f"counterpart prompt set for {run} must be exactly "
                f"{', '.join(path.name for path in expected)}; found {names}"
            )
        for prompt in expected:
            _required_prompt(prompt)
            label = prompt.stem
            jobs.append(
                CounterpartJob(
                    label,
                    prompt,
                    raw_dir / f"{label}.json",
                    log_dir / f"{label}.log",
                    COUNTERPART_SCHEMA,
                )
            )
    return tuple(jobs)


def _launch(
    job, *, executable: str, model: str, timeout: float, max_reasks: int = MAX_QUOTE_REASKS
) -> dict[str, object]:
    job.output.parent.mkdir(parents=True, exist_ok=True)
    job.log.parent.mkdir(parents=True, exist_ok=True)
    if job.output.exists():
        raise LaunchPlanError(f"refusing to overwrite counterpart output: {job.output}")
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


def _parse_plan(values: list[str]) -> dict[str, tuple[str, ...]]:
    plan: dict[str, tuple[str, ...]] = {}
    for value in values:
        if "=" not in value:
            raise LaunchPlanError("--batch-plan values must use run=001,002 syntax")
        run, suffixes = value.split("=", 1)
        parsed = tuple(item for item in suffixes.split(",") if item)
        if not run or not parsed:
            raise LaunchPlanError("--batch-plan values must include a run and at least one suffix")
        plan[run] = parsed
    return plan


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--runs", nargs="+", required=True)
    parser.add_argument("--batch-plan", action="append", required=True, help="run=001,002,...; repeat per run")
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
        plan = _parse_plan(args.batch_plan)
        if set(plan) != set(args.runs):
            raise LaunchPlanError("batch plan must cover exactly the requested runs")
        jobs = collect_jobs(args.root.resolve(), tuple(args.runs), plan)
        if args.plan_only:
            print(json.dumps([job.__dict__ for job in jobs], sort_keys=True))
            return 0
        existing = [str(job.output) for job in jobs if job.output.exists()]
        if existing:
            raise LaunchPlanError("refusing to overwrite counterpart outputs: " + ", ".join(existing))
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
        print(f"COUNTERPART_LAUNCH_REFUSED: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
