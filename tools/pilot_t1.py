#!/usr/bin/env python3
"""Minimal real T1 executor for SC-DEVWRITER-FEASIBILITY-PILOT v1.3 (tranche 1 only).

Two subcommands, both exit 1 with ``REFUSE <code>`` on a refusal:

  freeze --root NEW_DIR --frozen DIR --owner-provenance FILE
      Writes ``manifest.json`` (sample cells, the 73 planned slots, exact role
      routes with resolved binaries and credential references, per-role
      reservations, finite pools, owner provenance digest, contract digests)
      and starts the hash-chained ``ledger.jsonl``. A root that already exists
      is refused: a used output root never restarts its budget.

  run --root DIR --frozen DIR --manifest-sha256 SHA --owner-provenance FILE [--max-dispatch N]
      Replays the ledger (missing, corrupt or unchained -> refuse), takes an
      exclusive lock, then walks the frozen slot list in order. For each slot it
      builds the prompt with the accepted builders, appends a ``reserve`` entry
      (per-role reservation against the remaining pools) before the native
      process starts, persists the native stdout/stderr/exit/report under
      ``native/<attempt>/`` before the ``result`` entry, and only then validates
      with the accepted source-bound validators. Semantic failures are never
      re-asked; a transport failure with known usage gets the single spec retry.

  prepare-continuation --root NEW_DIR --parent-root STOPPED --parent-manifest-sha256 SHA
                       --parent-ledger-sha256 SHA --frozen DIR
      Offline. Verifies a stopped parent (manifest, chained ledger, native envelopes, author units, frozen
      digests, routes) without writing to it, and opens a distinct child root whose ledger carries every
      parent charge and imports only validated author units. `run` on the child additionally requires
      --continuation-decision: a separate file naming the child manifest digest (never the parent provenance).

Accounting (operative amendment, see .spec/STORY-261005-3o3qnu/t1-operative-amendment.md):
  * ``attempts`` counts role-request attempts against the historical cap of 100;
    it is not relabeled as "underlying calls". Native-visible calls and hidden
    retries are recorded separately; hidden retries are always ``unknown``.
  * Non-Muse routes: unknown usage (timeout, crash, unparseable report) consumes
    the whole reservation and stops further spend. An open reservation found on
    resume is such an interruption.
  * Muse (L2): soft telemetry. Its tokens are a lower bound; missing telemetry is
    recorded as unknown, not zero; its step bound is max_model_steps x requests.
  * Subscription routes: no USD figure is observed or enforced by this executor
    (list-price telemetry is recorded only as telemetry).

All labels are model agreement, never human-reference accuracy, and every
output root is pilot-ineligible for core qualification.

Preservation: the 12 output audits and 4 fixed controls use the frozen evaluator's
build_counterpart_audit_prompt / validate_counterpart_audit unchanged, over a trap-free
pilot frame (no seeded traps, so its trap-count and source-admission checks are vacuous by
construction; the audit checks are not). A control is a hand-built damaged copy of a pilot
source (one deleted fact quote, or one altered numeric token) persisted before dispatch and
audited against that source's validated inventory; it is ``detected`` only when a damaged fact
is lost/unresolved or bound as a contradiction, ``missed`` when the bound audit calls it
preserved, ``invalid`` when the audit evidence is not bound.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import corpus_contract as cc
from tools import pilot_contract as pc
from tools import pilot_prompts as pp
from tools.corpus_contract import ContractError, sha256_bytes

TRANCHE = 1
SALT = "pilot"
SPEC_DIR = cc.SPEC_DIR
SELECTION_JSON = SPEC_DIR / "tranche-1-budget-selection.json"
MUSE_JSON = SPEC_DIR / "muse-feasibility-amendment.json"
SELECTION_SHA256 = "0a78e07592563ac56d56ad5b11fd43834d4cd6b60336c8b3ecbe89a6376bab87"
C2_AMENDMENT = SPEC_DIR / "t1-c2-l1-amendment.md"
C2_AMENDMENT_SHA256 = "16752b211b3075ada445da1a7948c159b7a8e6ce4689ea264452352122cbd0f1"
OWNER_QUOTE = "ды херачь уже автономно и доделывай кор"
LABEL_CLAIM = "model-agreement; not human-reference accuracy; pilot-ineligible for core qualification"
POOLS = {"attempts": 100, "input_tokens": 500_000, "output_tokens": 200_000, "operator_seconds": 2 * 3600}
# The additive C2 path starts from the same finite pools. Kept as a separate
# binding so its offline overflow gate can be attacked without weakening the
# historical-parent validator in tests.
C2_POOLS = POOLS
TIMEOUTS = {"claude": 300, "codex": 300, "gemini": 300, "rwh": 180}
# Installed Gemini CLI 0.29.5 refuses `--approval-mode plan` (read-only) unless experimental.plan is on, and
# it fails that check before any model access. The flag is enabled per invocation through a task-owned system
# settings file (GEMINI_CLI_SYSTEM_SETTINGS_PATH; merged last, so a user setting cannot switch it off). The
# user account settings and login under ~/.gemini are read, never written.
GEMINI_SYSTEM_SETTINGS = {"experimental": {"plan": True}}
GEMINI_PROBE = (
    "const s = await import(process.argv[1]);"
    "const m = s.loadSettings(process.cwd()).merged;"
    "console.log(JSON.stringify({plan: m.experimental?.plan === true}));")
# Claude CLI defaults load a coding-agent system prompt, CLAUDE.md files, user/project settings (hooks,
# plugins) and skills. An inference slot needs none of them: the default prompt is replaced by this neutral
# line, setting sources are empty, CLAUDE.md and auto-memory loads are disabled, skills are off and the cwd is
# an empty directory outside any repository. The slot prompt itself still goes verbatim on stdin.
CLAUDE_SYSTEM_PROMPT = "Answer the user's message directly in your final response."
CLAUDE_ENV = {"CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}
MUSE_STEPS = 6
# role -> (model_id, effort, transport, credential reference). Checked against the accepted selection.
ROUTES = {
    "author": ("claude-sonnet-5-5", "medium", "claude", "claude-cli-login:~/.claude"),
    "fact_inventory": ("claude-sonnet-5-5", "low", "claude", "claude-cli-login:~/.claude"),
    "preservation_auditor": ("claude-sonnet-5-5", "medium", "claude", "claude-cli-login:~/.claude"),
    "oracle": ("claude-opus-5-5", "medium", "claude", "claude-cli-login:~/.claude"),
    "editor": ("gpt-6-luna", "medium", "codex", "codex-chatgpt-login:~/.codex/auth.json"),
    "labeller_L1": ("gemini-3.5-flash", None, "gemini", "gemini-oauth-personal:~/.gemini"),
    "labeller_L2": ("muse-spark-1.3", "low", "rwh", "works.relux.rwh.muse-login"),
}
SELECTION_ROLE = {"labeller_L1": "L1", "labeller_L2": "L2"}
VALIDATED = {"labeller_L1": "labels", "labeller_L2": "labels", "fact_inventory": "facts", "oracle": "oracle"}
NOT_DISPATCHED = "not_dispatched"
# Rework rev2 allocation revision (operative amendment), a delegated cost choice under the unchanged
# 500k/200k pools: (input, billed output incl. reasoning) per request, by slot language. Sized from the
# conservative bytes/3 estimate of in-contract maximum texts (pilot_prompts.DOC_BYTES). The selection
# file and its history are not edited; roles absent here keep the selection's reservation.
RESERVATION_REVISION = {
    "editor": {"en": (7000, 3000), "ru": (7000, 3000)},
    "fact_inventory": {"en": (3000, 2000), "ru": (4000, 2000)},
    "oracle": {"en": (3500, 1500), "ru": (4000, 1500)},
    "preservation_auditor": {"en": (7000, 3000), "ru": (18000, 6000)},
}
# The accepted Muse smoke (TASK-261006-159h60) ran this rwh, not the one on PATH (which has no `run`).
ACCEPTED_RWH = (".local", "share", "rwh", "bin", "rwh")  # under the operator HOME
CONTROLS = {"control-en-1": ("en", "delete_fact"), "control-en-2": ("en", "alter_number"),
            "control-ru-1": ("ru", "delete_fact"), "control-ru-2": ("ru", "alter_number")}


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- frozen manifest --------------------------------------------------------------


def load_routes() -> dict[str, dict[str, Any]]:
    """Exact routes; any drift from the accepted selection or Muse amendment refuses."""

    data = SELECTION_JSON.read_bytes()
    if sha256_bytes(data) != SELECTION_SHA256:
        raise ContractError("selection_hash_mismatch", str(SELECTION_JSON))
    selection = {r["role"]: r for r in json.loads(data)["roles"]}
    muse = json.loads(MUSE_JSON.read_bytes())["l2_binding"]
    routes = {}
    for role, (model, effort, transport, credential) in ROUTES.items():
        accepted = selection[SELECTION_ROLE.get(role, role)]
        if role == "labeller_L2":
            expected = (muse["model"], muse["effort"], muse["credential_reference"])
            if (model, effort, credential) != expected or muse["max_model_steps_per_turn"] != MUSE_STEPS:
                raise ContractError("route_drift", role)
        elif (accepted["model_id"], accepted["effort"], accepted["status"]) != (model, effort, "selected"):
            raise ContractError("route_drift", role)
        routes[role] = {"model_id": model, "effort": effort, "transport": transport, "binary": resolve_binary(transport),
                        "credential_ref": credential, "reservation": accepted["reservation"]}
    return routes


def resolve_binary(transport: str) -> str:
    """The native binary of a route. rwh must be the smoke-accepted build and must offer `run` (offline help)."""

    if transport != "rwh":
        binary = shutil.which(transport)
        if binary is None:
            raise ContractError("transport_missing", transport)
        if transport == "gemini":
            with tempfile.TemporaryDirectory(prefix="pilot-t1-gemini-probe-") as scratch:
                gemini_preflight(os.path.realpath(binary), Path(scratch))
        return os.path.realpath(binary)
    rwh = Path.home().joinpath(*ACCEPTED_RWH)
    if not os.access(rwh, os.X_OK):
        raise ContractError("transport_missing", str(rwh))
    try:
        usage = subprocess.run([str(rwh), "run", "--help"], capture_output=True, text=True, timeout=20,
                               check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ContractError("transport_route_unsupported", f"rwh run --help: {error}") from None
    flags = ("-bundle", "-out", "-provider", "-model", "-effort", "-max-model-steps", "-timeout", "-backend",
             "-bash-network")
    missing = [flag for flag in flags if flag not in usage.stdout + usage.stderr]
    if missing:
        raise ContractError("transport_route_unsupported", f"{rwh} run lacks {missing}")
    return os.path.realpath(rwh)


def gemini_isolation(workdir: Path) -> dict[str, str]:
    """Write the per-invocation system settings into a task-owned dir; return the env override that points at it."""

    path = workdir / "gemini-system-settings.json"
    path.write_text(json.dumps(GEMINI_SYSTEM_SETTINGS), "utf-8")
    return {"GEMINI_CLI_SYSTEM_SETTINGS_PATH": str(path)}


def gemini_preflight(binary: str, workdir: Path, env: dict[str, str] | None = None) -> None:
    """Offline: load the installed CLI's own settings merge with the exact env and cwd of the dispatch and refuse
    unless plan mode would be accepted. Runs no model, prints only one boolean, never the settings themselves."""

    settings_js = Path(binary).parent / "src" / "config" / "settings.js"
    if not settings_js.is_file():
        raise ContractError("transport_route_unsupported", f"gemini settings loader not found at {settings_js}")
    child_env = dict(os.environ, **(env if env is not None else gemini_isolation(workdir)))
    try:
        probe = subprocess.run(["node", "--input-type=module", "-e", GEMINI_PROBE, settings_js.as_uri()],
                               capture_output=True, text=True, cwd=workdir, env=child_env, timeout=30, check=False)
        verdict = json.loads(probe.stdout.strip().splitlines()[-1])
    except (OSError, subprocess.TimeoutExpired, ValueError, IndexError):
        raise ContractError("transport_route_unsupported", "gemini plan-mode probe failed to read") from None
    if verdict.get("plan") is not True:
        raise ContractError("transport_route_unsupported", "gemini --approval-mode plan needs experimental.plan")


def slot_language(cell: str, slot: str) -> str:
    return CONTROLS[slot][0] if cell == "fixed" else cell[:2]


def slot_reservations(slots: list[list[str]], routes: dict[str, dict[str, Any]]) -> dict[str, dict[str, int]]:
    """Frozen per-slot reservation; a retry of a slot reserves the same amount again."""

    out = {}
    for cell, role, slot in slots:
        base = routes[role]["reservation"]
        tier = RESERVATION_REVISION.get(role, {}).get(slot_language(cell, slot))
        amount = tier or (base["input_tokens"], base["billed_output_tokens_incl_reasoning"])
        out[f"{cell}/{role}/{slot}"] = {"input_tokens": amount[0], "output_tokens": amount[1]}
    return out


def planned_reservation(reservations: dict[str, dict[str, int]]) -> dict[str, int]:
    """Full-ledger worst case: every planned slot charged its whole reservation once, no retries.

    It bounds prompt-sized reservations only; native hidden overhead (Muse harness, CLI system prompts) is
    charged from observed usage afterwards and can stop the run on a pool breach."""

    total = {field: sum(r[field] for r in reservations.values()) for field in ("input_tokens", "output_tokens")}
    for field, amount in total.items():
        if amount > POOLS[field]:
            raise ContractError("planned_reservation_over_pool", f"{field}: {amount} > {POOLS[field]}")
    return total


def read_provenance(path: Path) -> dict[str, str]:
    try:
        data = path.read_bytes()
    except OSError as error:
        raise ContractError("owner_provenance_unreadable", f"{path}: {error.strerror}") from None
    if OWNER_QUOTE not in data.decode("utf-8", "replace"):
        raise ContractError("owner_provenance_mismatch", "owner message quote absent")
    return {"path": str(path.resolve()), "sha256": sha256_bytes(data), "date": "2026-10-07", "quote": OWNER_QUOTE}


def freeze(root: Path, frozen: Path, provenance: Path) -> dict[str, Any]:
    if root.exists():
        raise ContractError("output_root_used", f"{root}: a previously used root never restarts its budget")
    frame = cc.load_frozen(frozen)
    pp.load_evaluator(frozen)
    spec = pc.load_pilot_spec()
    slots = [list(s) for s in pc.planned_slots(spec, TRANCHE)]
    if len(slots) != 73 or pc.tranche_cap(spec, TRANCHE) != POOLS["attempts"]:
        raise ContractError("plan_drift", f"{len(slots)} slots")
    routes = load_routes()
    reservations = slot_reservations(slots, routes)
    manifest = {
        "schema": "pilot-t1-manifest/1", "tranche": TRANCHE, "created_at": now(),
        "cells": spec["cell_schedule"]["1"], "slots": slots, "routes": routes, "pools": POOLS,
        "slot_reservations": reservations, "planned_reservation": planned_reservation(reservations),
        "reservation_revision": RESERVATION_REVISION,
        "owner_provenance": read_provenance(provenance), "label_claim": LABEL_CLAIM,
        "muse": {"max_model_steps_per_request": MUSE_STEPS, "step_bound": MUSE_STEPS * 6,
                 "hidden_retries": "unknown", "accounting": "soft-lower-bound"},
        "usd": "not observed or enforced: subscription routes; USD10 extra-fee cap stays an operator stop",
        "digests": {"pilot_spec": pc.PILOT_JSON_SHA256, "selection": SELECTION_SHA256,
                    "muse_amendment": sha256_bytes(MUSE_JSON.read_bytes()),
                    "evaluator": pp.EVALUATOR_SHA256, **frame["hashes"]},
        "salt": SALT, "authority": "owner-message provenance; not a signature; no T2/T3 or confirmatory authority",
    }
    root.mkdir(parents=True)
    body = json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True).encode() + b"\n"
    (root / "manifest.json").write_bytes(body)
    Ledger(root, sha256_bytes(body), create=True)
    return {"root": str(root), "manifest_sha256": sha256_bytes(body), "slots": len(slots), "live_calls_made": 0}


# --- offline continuation of a permanently stopped root ----------------------------
# See .spec/STORY-261005-3o3qnu/t1-continuation-c1.md. The stopped parent is read, never written; it keeps
# refusing `run`. A distinct child root imports the parent's charges and its validated author units, so the
# historical pools never reset, and it refuses to dispatch until a separate continuation decision is bound.

# Operator labor carried per parent root: the larger of observed session seconds and this estimate. The
# T1 parent session logged 33s; the operator estimate was ~10 minutes. Neither is exact human labor.
CARRIED_OPERATOR_ESTIMATE_SECONDS = 600
DECISION_MARKER = "CONTINUATION-DECISION"
C2_DECISION_MARKER = "C2-CONTINUATION-DECISION"
# C1 remains a pinned historical input with the accepted medium editor route.
# C2 derives this owner-approved release route natively for both the governed
# editor and the L1 Gemini-to-Codex substitution.
C2_EDITOR_ROUTE = ("gpt-6-luna", "max", "codex", "codex-chatgpt-login:~/.codex/auth.json")
C2_L1_ROUTE = C2_EDITOR_ROUTE


def _file_sha(path: Path, code: str) -> str:
    try:
        return sha256_bytes(path.read_bytes())
    except OSError:
        raise ContractError(code, str(path)) from None


def verify_parent(parent: Path, parent_sha: str, frozen: Path, ledger_sha: str) -> dict[str, Any]:
    """Re-derive everything a child imports from the stopped parent's own evidence; refuse any drift."""

    try:
        body = (parent / "manifest.json").read_bytes()
    except OSError:
        raise ContractError("parent_manifest_missing", str(parent)) from None
    if sha256_bytes(body) != parent_sha:
        raise ContractError("parent_manifest_hash_mismatch", str(parent))
    manifest = json.loads(body)
    if "continuation" in manifest:
        raise ContractError("parent_is_continuation", "chained continuations are out of scope")
    frame = cc.load_frozen(frozen)
    pp.load_evaluator(frozen)
    current = {"pilot_spec": pc.PILOT_JSON_SHA256, "selection": SELECTION_SHA256, "evaluator": pp.EVALUATOR_SHA256,
               "muse_amendment": sha256_bytes(MUSE_JSON.read_bytes()), **frame["hashes"]}
    if manifest["digests"] != current:
        raise ContractError("parent_core_incompatible", "frozen core/evaluator/spec digests differ")
    if manifest["pools"] != POOLS or manifest["slots"] != [list(s) for s in pc.planned_slots(pc.load_pilot_spec(),
                                                                                              TRANCHE)]:
        raise ContractError("parent_plan_incompatible", "pools or planned slots differ")
    for role, route in manifest["routes"].items():
        model, effort, transport, credential = ROUTES[role]
        if (route["model_id"], route["effort"], route["transport"], route["credential_ref"]) != (
                model, effort, transport, credential):
            raise ContractError("parent_route_incompatible", role)
    ledger_bytes = (parent / "ledger.jsonl").read_bytes() if (parent / "ledger.jsonl").exists() else b""
    if sha256_bytes(ledger_bytes) != ledger_sha:  # pins the final line too; the chain alone cannot
        raise ContractError("parent_ledger_hash_mismatch", str(parent / "ledger.jsonl"))
    parent_ledger = Ledger(parent, parent_sha)
    lines = parent_ledger.lines
    state = tally(lines)
    if not state["stopped"]:
        raise ContractError("parent_not_stopped", "a live root resumes itself; only a stopped root is continued")
    if state["open"]:
        raise ContractError("parent_open_reservation", str(sorted(state["open"])))
    results = {e["attempt"]: e for e in lines if e["type"] == "result"}
    reserves = {e["attempt"]: e for e in lines if e["type"] == "reserve"}
    imported, failed, evidence = {}, {}, {}
    for key, slot in state["done"].items():
        cell, role, _ = key.split("/")
        if role != "author" or slot["status"] != "valid":
            continue  # only validated author units are reused; every other slot is observed again
        attempt = slot["final"]
        if results[attempt].get("outcome") != "ok":
            raise ContractError("parent_shape_unsupported",
                                f"{attempt}: author result outcome is {results[attempt]['outcome']!r}")
        native = parent / "native" / attempt
        prompt_sha = _file_sha(native / "prompt.txt", "parent_evidence_missing")
        if prompt_sha != reserves[attempt]["prompt_sha256"]:
            raise ContractError("parent_evidence_tampered", f"{attempt}: prompt")
        stdout = (native / "stdout.txt").read_bytes() if (native / "stdout.txt").exists() else None
        if stdout is None:
            raise ContractError("parent_evidence_missing", f"{attempt}: stdout")
        text, usage = parse_native(reserves[attempt]["route"]["transport"], native, stdout)
        if text is None or usage != results[attempt]["usage"]:
            raise ContractError("parent_evidence_tampered", f"{attempt}: native envelope vs ledger result")
        try:
            record = json.loads(strip_fence(text))
        except ValueError:
            raise ContractError("parent_evidence_tampered", f"{attempt}: author body") from None
        unit_path = parent / "artifacts" / f"unit-{cell}.json"
        try:
            unit_bytes = unit_path.read_bytes()
        except OSError:
            raise ContractError("parent_evidence_missing", str(unit_path)) from None
        if unit_bytes != json.dumps({"cell": cell, "language": cell[:2], **record}, ensure_ascii=False,
                                    indent=2).encode():  # exact bytes Run.save wrote from the native output
            raise ContractError("parent_evidence_tampered", f"{unit_path.name} differs from the native output")
        imported[key] = {"parent_attempt": attempt, "unit": unit_path.name, "unit_sha256": sha256_bytes(unit_bytes),
                         "stdout_sha256": sha256_bytes(stdout), "prompt_sha256": prompt_sha,
                         "stderr_sha256": _file_sha(native / "stderr.txt", "parent_evidence_missing"),
                         "exit_sha256": _file_sha(native / "exit_code.txt", "parent_evidence_missing")}
        evidence[unit_path.name] = unit_bytes
    imported_attempts = {v["parent_attempt"] for v in imported.values()}
    for attempt, reserve in reserves.items():  # in ledger order: the last attempt of a slot wins
        if attempt in imported_attempts:
            continue
        if results[attempt]["outcome"] not in ("transport_failure", "interrupted"):
            # Supported parent shape is {validated author imports, no-output transport failures}; any other
            # observed outcome would be silently observed again in the child, which is a semantic reroll.
            raise ContractError("parent_shape_unsupported", f"{attempt}: {results[attempt]['outcome']}")
        if not _confirmed_no_output(parent / "native" / attempt):
            raise ContractError("parent_failed_slot_has_output",
                                f"{attempt}: a failed slot with any (or unreadable) model output is never redispatched")
        failed[reserve["slot_key"]] = attempt  # charged and kept in parent evidence; one repaired attempt
    observed_seconds = state["operator_seconds"]
    carried = {"attempts": state["attempts"], "input_tokens": state["input_tokens"],
               "output_tokens": state["output_tokens"], "native_visible_calls": state["native_visible_calls"],
               "muse_requests": state["muse_requests"],
               "operator_seconds": max(observed_seconds, CARRIED_OPERATOR_ESTIMATE_SECONDS),
               "operator_seconds_observed": observed_seconds,
               "operator_seconds_basis": f"max(observed session {observed_seconds}s, operator estimate "
                                         f"{CARRIED_OPERATOR_ESTIMATE_SECONDS}s); not exact human labor"}
    return {"manifest": manifest, "ledger_sha256": sha256_bytes(ledger_bytes), "ledger_head": parent_ledger.head,
            "stop": state["stopped"], "carried": carried, "imported": imported,
            "transport_failed": failed, "units": evidence}


def _confirmed_no_output(native: Path) -> bool:
    """True only for a readable, empty stdout and no side-channel response; anything ambiguous is output."""
    try:
        stdout = (native / "stdout.txt").read_bytes()
    except OSError:
        return False  # an unreadable envelope is not a proved absence
    if stdout.strip():
        return False  # any bytes, even framing or partial JSON without usage, may carry a model response
    return not any((native / name).exists() for name in ("last_message.txt", "rwh"))


def load_c2_amendment() -> dict[str, str]:
    """Load the additive L1 preregistration without treating it as release authority."""

    try:
        data = C2_AMENDMENT.read_bytes()
    except OSError:
        raise ContractError("c2_amendment_missing", str(C2_AMENDMENT)) from None
    digest = sha256_bytes(data)
    if digest != C2_AMENDMENT_SHA256:
        raise ContractError("c2_amendment_hash_mismatch", str(C2_AMENDMENT))
    text = data.decode("utf-8", "strict")
    required = (
        "Status: **OWNER-APPROVED OFFLINE RELEASE; NO PROVIDER CALL.**",
        "| `labeller_L1` | `gpt-6-luna` | `max` | existing Codex CLI |",
        "| `editor` | `gpt-6-luna` / `max` | Codex CLI |",
        "`C2-CONTINUATION-DECISION <C2 manifest sha256>`",
        "No semantic qualification or accuracy conclusion may",
    )
    for marker in required:
        if marker not in text:
            raise ContractError("c2_amendment_invalid", marker)
    return {"path": str(C2_AMENDMENT.resolve()), "sha256": digest}


def _read_pinned_manifest(root: Path, digest: str, missing_code: str, mismatch_code: str
                          ) -> tuple[bytes, dict[str, Any]]:
    try:
        body = (root / "manifest.json").read_bytes()
    except OSError:
        raise ContractError(missing_code, str(root / "manifest.json")) from None
    if sha256_bytes(body) != digest:
        raise ContractError(mismatch_code, str(root / "manifest.json"))
    try:
        return body, json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ContractError("manifest_malformed", str(root / "manifest.json")) from None


def _historical_route_check(manifest: dict[str, Any], code: str = "parent_route_incompatible") -> None:
    """Check the complete historical roster, including its persisted binary identity.

    A historical route is an executable envelope, not just a model/transport
    tuple.  Resolve each declared transport in the explicit execution
    environment and require the persisted binary to be the same executable
    before C2 can copy the route into a child.  The caller may then replace the
    declared L1 envelope, but it must never silently carry a forged historical
    binary into the child.
    """

    routes = manifest.get("routes")
    if not isinstance(routes, dict) or set(routes) != set(ROUTES):
        raise ContractError(code, "role set")
    for role, route in routes.items():
        if not isinstance(route, dict):
            raise ContractError(code, role)
        model, effort, transport, credential = ROUTES[role]
        if (route.get("model_id"), route.get("effort"), route.get("transport"), route.get("credential_ref")) != (
                model, effort, transport, credential):
            raise ContractError(code, role)
        if route.get("binary") != resolve_binary(transport):
            raise ContractError(code, f"{role}: binary")


def _c2_routes(c1_manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Derive the C2 max release while preserving the pinned C1 route evidence."""

    _historical_route_check(c1_manifest, "parent_route_incompatible")
    routes = {role: dict(route) for role, route in c1_manifest["routes"].items()}
    historical_editor = routes["editor"]
    binary = resolve_binary("codex")
    if binary != historical_editor.get("binary"):
        raise ContractError("transport_binary_changed", "editor/C2 L1 Codex binary")
    editor = dict(historical_editor)
    editor.update({"model_id": C2_EDITOR_ROUTE[0], "effort": C2_EDITOR_ROUTE[1],
                   "transport": C2_EDITOR_ROUTE[2], "credential_ref": C2_EDITOR_ROUTE[3], "binary": binary})
    routes["editor"] = editor
    l1 = dict(routes["labeller_L1"])
    l1.update({"model_id": C2_L1_ROUTE[0], "effort": C2_L1_ROUTE[1], "transport": C2_L1_ROUTE[2],
               "credential_ref": C2_L1_ROUTE[3], "binary": binary})
    routes["labeller_L1"] = l1
    return routes


def _plan_binding(manifest: dict[str, Any]) -> dict[str, Any]:
    """The complete immutable plan carried from the frozen parent."""

    return {field: manifest.get(field) for field in (
        "cells", "slots", "routes", "pools", "slot_reservations", "planned_reservation",
        "reservation_revision", "digests", "label_claim", "muse", "usd", "salt", "authority",
    )}


def _derive_c2_manifest(found: dict[str, Any], c1: Path, c1_sha: str, c1_ledger_sha: str,
                        original: Path, original_sha: str, original_ledger_sha: str,
                        amendment: dict[str, str], routes: dict[str, dict[str, Any]],
                        created_at: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Rebuild the C2 child binding from the validated parents, never from child claims."""

    source_manifest = found["original_manifest"]
    source_slots = [list(slot) for slot in source_manifest["slots"]]
    all_keys = [f"{cell}/{role}/{slot}" for cell, role, slot in source_slots]
    imported = found["imported"]
    if len(all_keys) != len(set(all_keys)) or not set(imported).issubset(all_keys):
        raise ContractError("c2_parent_plan_invalid", "duplicate or unexplained imported slot")
    remaining_keys = [key for key in all_keys if key not in imported]
    remaining = {field: sum(source_manifest["slot_reservations"][key][field] for key in remaining_keys)
                 for field in ("input_tokens", "output_tokens")}
    carried = {field: found["c1_state"][field] for field in
               ("attempts", "input_tokens", "output_tokens", "operator_seconds", "native_visible_calls",
                "muse_requests")}
    headroom = {field: C2_POOLS[field] - carried[field]
                for field in ("attempts", "input_tokens", "output_tokens", "operator_seconds")}
    if carried["operator_seconds"] >= C2_POOLS["operator_seconds"]:
        raise ContractError("operator_hours", str(carried["operator_seconds"]))
    for field in ("input_tokens", "output_tokens"):
        if remaining[field] > headroom[field]:
            raise ContractError("planned_reservation_over_pool", f"{field}: {remaining[field]} > {headroom[field]}")
    if len(remaining_keys) > headroom["attempts"]:
        raise ContractError("planned_reservation_over_pool", f"attempts: {len(remaining_keys)}")

    manifest = json.loads(json.dumps(source_manifest))
    manifest.update({"schema": "pilot-t1-manifest/1+c2-l1-amendment", "created_at": created_at,
                     "routes": routes, "amendment": amendment})
    manifest.pop("continuation", None)
    manifest["c2_continuation"] = {
        "generation": "C2", "original_root": str(original.resolve()), "original_manifest_sha256": original_sha,
        "original_ledger_sha256": original_ledger_sha, "c1_root": str(c1.resolve()),
        "c1_manifest_sha256": c1_sha, "c1_ledger_sha256": c1_ledger_sha,
        "c1_ledger_head": found["c1_ledger_head"], "c1_stop": found["c1_state"]["stopped"],
        "carried": carried, "imported_slots": imported, "transport_failed_slots": found["c1_failed"],
        "remaining_slots": len(remaining_keys), "remaining_planned_reservation": remaining,
        "headroom_after_carry": headroom,
        "decision": {"status": "required", "marker": C2_DECISION_MARKER,
                     "rule": "a separate genuine C2 decision naming this manifest digest is required; the C1 "
                             "marker and original provenance are refused"},
        "pools": "historical T1 pools, cumulative with original and C1; no reset, no increase, no C3"}
    return manifest, {"remaining": remaining, "carried": carried, "headroom": headroom,
                      "remaining_keys": remaining_keys}


def _validate_c2_manifest(candidate: dict[str, Any], expected: dict[str, Any]) -> None:
    """Reject child plan edits at C2 run entry, while allowing only its timestamp to differ."""

    actual = {key: value for key, value in candidate.items() if key != "created_at"}
    wanted = {key: value for key, value in expected.items() if key != "created_at"}
    if actual == wanted:
        return
    if candidate.get("cells") != expected.get("cells") or candidate.get("slots") != expected.get("slots"):
        raise ContractError("c2_manifest_plan_drift", "slots or controls differ from the pinned derivation")
    if (candidate.get("slot_reservations") != expected.get("slot_reservations")
            or candidate.get("planned_reservation") != expected.get("planned_reservation")
            or candidate.get("reservation_revision") != expected.get("reservation_revision")):
        raise ContractError("c2_manifest_reservation_drift", "reservations differ from the pinned derivation")
    if (candidate.get("pools") != expected.get("pools")
            or candidate.get("c2_continuation", {}).get("headroom_after_carry")
            != expected.get("c2_continuation", {}).get("headroom_after_carry")
            or candidate.get("c2_continuation", {}).get("pools")
            != expected.get("c2_continuation", {}).get("pools")):
        raise ContractError("c2_manifest_pool_drift", "pools or headroom differ from the pinned derivation")
    actual_link = candidate.get("c2_continuation", {})
    expected_link = expected.get("c2_continuation", {})
    if (actual_link.get("imported_slots") != expected_link.get("imported_slots")
            or actual_link.get("transport_failed_slots") != expected_link.get("transport_failed_slots")
            or actual_link.get("remaining_slots") != expected_link.get("remaining_slots")):
        raise ContractError("c2_manifest_ledger_drift", "import map or child count differs from the pinned derivation")
    if any(actual_link.get(field) != expected_link.get(field) for field in (
        "generation", "original_root", "original_manifest_sha256", "original_ledger_sha256", "c1_root",
        "c1_manifest_sha256", "c1_ledger_sha256", "c1_ledger_head", "c1_stop", "carried", "decision")):
        raise ContractError("c2_manifest_lineage_drift", "parent lineage differs from the pinned derivation")
    raise ContractError("c2_manifest_drift", "child manifest differs from the pinned derivation")


def _ledger_body(entry: dict[str, Any]) -> dict[str, Any]:
    """Drop hash-chain metadata and timestamps before comparing prepared records."""

    return {key: value for key, value in entry.items() if key not in ("seq", "prev_sha256", "at")}


def _is_nonnegative_int(value: Any) -> bool:
    """Return whether a persisted charge is an actual finite integer counter."""

    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _native_count(value: Any) -> int:
    """Validate one raw native counter before any sums can hide a malformed component."""

    if not _is_nonnegative_int(value):
        raise ValueError("native usage counter is not a non-negative integer")
    return value


def _validate_c2_usage_shape(usage: Any, transport: str, attempt: str, interrupted: bool = False) -> None:
    """Validate the persisted usage union before C2 accounting consumes it.

    Non-Muse known usage is a measured pair of non-negative integer counters.
    Non-Muse unknown usage has no counters at all.  Muse is the only route that
    may carry a lower-bound usage record with missing counters; present values
    still have to be non-negative integers.
    """

    if not isinstance(usage, dict) or "known" not in usage \
            or "input_tokens" not in usage or "output_tokens" not in usage:
        raise ContractError("c2_usage_charge_invalid", f"{attempt}: usage shape is incomplete")
    known = usage["known"]
    if known is True:
        if transport == "rwh" or "lower_bound" in usage:
            raise ContractError("c2_usage_charge_invalid", f"{attempt}: Muse usage is not measured usage")
        for field in ("input_tokens", "output_tokens"):
            if not _is_nonnegative_int(usage[field]):
                raise ContractError("c2_usage_charge_invalid", f"{attempt}: {field} is not a non-negative integer")
        return
    if known is not False:
        raise ContractError("c2_usage_charge_invalid", f"{attempt}: known flag is not boolean")
    if transport == "rwh":
        if usage.get("lower_bound") is not True:
            if interrupted and usage["input_tokens"] is None and usage["output_tokens"] is None \
                    and "lower_bound" not in usage:
                return
            raise ContractError("c2_usage_charge_invalid", f"{attempt}: Muse lower-bound marker is missing")
        for field in ("input_tokens", "output_tokens"):
            value = usage[field]
            if value is not None and not _is_nonnegative_int(value):
                raise ContractError("c2_usage_charge_invalid", f"{attempt}: {field} is not a valid lower bound")
        steps = usage.get("max_model_steps")
        if steps is not None and (not _is_nonnegative_int(steps) or steps != MUSE_STEPS):
            raise ContractError("c2_usage_charge_invalid", f"{attempt}: Muse step bound is malformed")
        return
    if "lower_bound" in usage or usage["input_tokens"] is not None or usage["output_tokens"] is not None:
        raise ContractError("c2_usage_charge_invalid", f"{attempt}: non-Muse unknown usage has a charge")


def _validate_c2_charge_pair(value: Any, attempt: str) -> None:
    """Validate a persisted reservation pair before it reaches cumulative tallying."""

    if not isinstance(value, dict) or not all(_is_nonnegative_int(value.get(field))
                                              for field in ("input_tokens", "output_tokens")):
        raise ContractError("c2_reservation_charge_invalid", f"{attempt}: reservation charge is malformed")


def _c2_import_prefix(found: dict[str, Any], link: dict[str, Any], lines: list[dict[str, Any]]) -> int:
    """Require the exact genesis/import/imported-slot prefix emitted by prepare-c2."""

    imported = found["imported"]
    prefix_len = 2 + len(imported)
    if len(lines) < prefix_len:
        raise ContractError("c2_imported_slot_drift", "prepared imported-slot prefix is incomplete")
    expected_import = {
        "type": "import", "original_manifest_sha256": link["original_manifest_sha256"],
        "original_ledger_sha256": link["original_ledger_sha256"], "c1_manifest_sha256": link["c1_manifest_sha256"],
        "c1_ledger_sha256": link["c1_ledger_sha256"], "carried": link["carried"],
    }
    if _ledger_body(lines[1]) != expected_import:
        raise ContractError("c2_carry_mismatch", "prepared import record differs from the pinned C1 total")
    for offset, (key, item) in enumerate(imported.items(), 2):
        expected_slot = {"type": "slot", "slot_key": key, "status": "valid", "code": "imported_from_c1",
                         "final": item["parent_attempt"], "imported": True, "label_claim": None}
        if _ledger_body(lines[offset]) != expected_slot:
            raise ContractError("c2_imported_slot_drift", f"prepared imported slot {key} differs")
    return prefix_len


def _validate_c2_tail(root: Path, manifest: dict[str, Any], link: dict[str, Any],
                      lines: list[dict[str, Any]], prefix_len: int) -> None:
    """Validate append-only local C2 records while allowing a bounded partial resume."""

    imported_keys = set(link["imported_slots"])
    planned_keys = {f"{cell}/{role}/{slot}" for cell, role, slot in manifest["slots"]}
    local_keys = planned_keys - imported_keys
    slots: dict[str, dict[str, Any]] = {}
    reserves: dict[str, dict[str, Any]] = {}
    results: dict[str, dict[str, Any]] = {}
    sessions: dict[str, dict[str, Any]] = {}
    executions: dict[str, dict[str, Any]] = {}
    reserve_indices: dict[str, int] = {}
    final_attempt_slots: dict[str, str] = {}
    decisions = 0
    open_attempts: list[str] = []
    stop_count = 0
    stop_codes: list[Any] = []
    for index, entry in enumerate(lines[prefix_len:], prefix_len):
        kind = entry.get("type")
        if kind == "slot":
            key = entry.get("slot_key")
            if key in imported_keys:
                raise ContractError("c2_imported_slot_drift", f"imported slot {key} appears in local tail")
            if key not in local_keys or key in slots or entry.get("imported") is not None:
                raise ContractError("c2_ledger_shape", f"unexplained local slot {key}")
            status = entry.get("status")
            if status not in ("valid", "invalid", NOT_DISPATCHED):
                raise ContractError("c2_ledger_shape", f"unsupported slot status {status}")
            _cell, role, _ = key.split("/") if isinstance(key, str) and key.count("/") == 2 else (None, None, None)
            if status == NOT_DISPATCHED:
                if not isinstance(entry.get("reason"), str) or "final" in entry:
                    raise ContractError("c2_ledger_shape", f"not-dispatched slot {key} has a result shape")
            else:
                expected_claim = LABEL_CLAIM if role in VALIDATED else None
                if entry.get("label_claim") != expected_claim or not isinstance(entry.get("final"), str):
                    raise ContractError("c2_ledger_shape", f"slot {key} is not tied to a result")
            slots[key] = entry
        elif kind == "reserve":
            key, attempt = entry.get("slot_key"), entry.get("attempt")
            if key not in local_keys or not isinstance(attempt, str) or attempt in reserves:
                raise ContractError("c2_ledger_shape", f"unexplained reservation {attempt}")
            role = key.split("/")[1] if isinstance(key, str) and key.count("/") == 2 else None
            if role is None or entry.get("route") != manifest["routes"].get(role) \
                    or entry.get("reserved") != manifest["slot_reservations"].get(key):
                raise ContractError("c2_manifest_reservation_drift", f"reservation for {key} is not bound")
            _validate_c2_charge_pair(entry.get("reserved"), attempt)
            if not _is_nonnegative_int(entry.get("prepared_input_estimate")):
                raise ContractError("c2_reservation_charge_invalid", f"{attempt}: input estimate is malformed")
            if not isinstance(entry.get("prompt_sha256"), str) or len(entry["prompt_sha256"]) != 64:
                raise ContractError("c2_ledger_shape", f"reservation {attempt} has no prompt binding")
            reserves[attempt] = entry
            reserve_indices[attempt] = index
        elif kind == "result":
            attempt = entry.get("attempt")
            if attempt not in reserves or attempt in results:
                raise ContractError("c2_ledger_shape", f"result {attempt} has no unique reservation")
            if entry.get("outcome") not in ("ok", "transport_failure", "interrupted") \
                    or not isinstance(entry.get("usage"), dict):
                raise ContractError("c2_ledger_shape", f"result {attempt} is not a bounded transport result")
            _validate_c2_usage_shape(entry["usage"], reserves[attempt]["route"]["transport"], attempt,
                                     interrupted=entry["outcome"] == "interrupted")
            if not _is_nonnegative_int(entry.get("native_visible_calls")):
                raise ContractError("c2_ledger_shape", f"result {attempt} has malformed native call count")
            results[attempt] = entry
        elif kind == "decision":
            decisions += 1
            if decisions > 1 or not isinstance(entry.get("sha256"), str):
                raise ContractError("c2_ledger_shape", "C2 decision record is duplicated or malformed")
        elif kind == "session":
            if not _is_nonnegative_int(entry.get("seconds")) or entry["seconds"] < 1:
                raise ContractError("c2_ledger_shape", "session duration is not bounded")
            execution_id = entry.get("execution_id")
            if not isinstance(execution_id, str) or not execution_id or execution_id in sessions:
                raise ContractError("c2_session_completeness", "session is not tied to one unique execution")
            sessions[execution_id] = entry
        elif kind == "execution":
            execution_id = entry.get("execution_id")
            if not isinstance(execution_id, str) or not execution_id or execution_id in executions:
                raise ContractError("c2_session_completeness", "execution record is not uniquely identified")
            if entry.get("status") not in ("completed", "stopped"):
                raise ContractError("c2_session_completeness", f"execution {execution_id} has no bounded status")
            if not all(_is_nonnegative_int(entry.get(field)) and entry[field] >= 1
                       for field in ("start_seq", "end_seq", "session_seq")):
                raise ContractError("c2_session_completeness", f"execution {execution_id} has malformed bounds")
            executions[execution_id] = entry
        elif kind == "stop":
            stop_count += 1
            if stop_count > 1:
                raise ContractError("c2_ledger_shape", "multiple stop records")
            stop_codes.append(entry.get("code"))
        else:
            raise ContractError("c2_ledger_shape", f"unexpected ledger entry {kind}")

    # A completed local executor invocation emits one session and one following
    # execution marker.  The marker binds the session to the finite ledger
    # range that it charged; a post-session budget stop is part of that range
    # because the session charge is what exposed the overrun.  This is local
    # completeness bookkeeping, not a trusted external attestation.  A
    # prepared child has neither pair yet, while a crash may leave one current
    # open reservation without a pair.
    execution_spans: list[tuple[int, int, dict[str, Any], dict[str, Any]]] = []
    missing_session_ids = set(executions) - set(sessions)
    missing_execution_ids = set(sessions) - set(executions)
    if missing_session_ids or missing_execution_ids:
        raise ContractError("c2_session_completeness", "a session/execution pair is incomplete")
    for execution_id, execution in executions.items():
        session = sessions.get(execution_id)
        session_seq = session.get("seq") if session is not None else execution["session_seq"]
        end_seq = execution.get("end_seq")
        if (execution.get("session_seq") != session_seq
                or not isinstance(end_seq, int) or end_seq < session_seq
                or execution.get("seq") != end_seq + 1
                or execution.get("start_seq") > session_seq):
            raise ContractError("c2_session_completeness", f"execution {execution_id} does not bound its session")
        post_session = [entry for entry in lines[prefix_len:]
                        if isinstance(entry.get("seq"), int)
                        and session_seq < entry["seq"] <= end_seq]
        if end_seq > session_seq and (len(post_session) != 1 or post_session[0].get("type") != "stop"):
            raise ContractError("c2_session_completeness", f"execution {execution_id} has unbound post-session records")
        if execution["start_seq"] <= prefix_len:
            raise ContractError("c2_session_completeness", f"execution {execution_id} reaches the prepared prefix")
        execution_spans.append((execution["start_seq"], end_seq, execution, session))
    previous_marker = prefix_len
    for start, end, execution, _session in sorted(execution_spans, key=lambda item: item[2]["seq"]):
        if start <= previous_marker:
            raise ContractError("c2_session_completeness", "execution ranges overlap or are out of order")
        previous_marker = execution["seq"]

    def covered_by_execution(entry: dict[str, Any]) -> bool:
        seq = entry.get("seq")
        return isinstance(seq, int) and any(start <= seq <= end for start, end, _execution, _session in execution_spans)

    by_key: dict[str, list[dict[str, Any]]] = {}
    retry_children: dict[str, list[str]] = {}
    for reserve in reserves.values():
        by_key.setdefault(reserve["slot_key"], []).append(reserve)
        retry_of = reserve.get("retry_of")
        if retry_of is not None:
            retry_children.setdefault(retry_of, []).append(reserve["attempt"])
    failed = link["transport_failed_slots"]
    for key, entries in by_key.items():
        entries.sort(key=lambda item: reserve_indices[item["attempt"]])
        base = key.replace("/", ".")
        first_attempt, first_retry = ((base + ".c2", failed[key]) if key in failed else (base, None))
        if entries[0]["attempt"] != first_attempt or entries[0].get("retry_of") != first_retry:
            raise ContractError("c2_ledger_shape", f"first reservation for {key} is not the bounded C2 attempt")
        if len(entries) > 2 or (len(entries) == 2 and
                                (entries[1]["attempt"] != entries[0]["attempt"] + ".retry"
                                 or entries[1].get("retry_of") != entries[0]["attempt"])):
            raise ContractError("c2_ledger_shape", f"retry chain for {key} is not bounded")

    for attempt, reserve in reserves.items():
        if attempt not in results:
            open_attempts.append(attempt)
            continue
        result = results[attempt]
        if result["outcome"] == "interrupted":
            if result.get("native_visible_calls") != 0:
                raise ContractError("c2_ledger_shape", f"interrupted {attempt} claims a provider call")
            continue
        native = root / "native" / attempt
        required = [native / name for name in ("prompt.txt", "stdout.txt", "stderr.txt", "exit_code.txt")]
        if any(not path.is_file() for path in required) \
                or _file_sha(native / "prompt.txt", "c2_ledger_shape") != reserve["prompt_sha256"]:
            raise ContractError("c2_ledger_shape", f"result {attempt} is not tied to native evidence")
        try:
            stdout = (native / "stdout.txt").read_bytes()
            prompt = (native / "prompt.txt").read_text("utf-8")
            text, usage = parse_native(reserve["route"]["transport"], native, stdout)
            code = (native / "exit_code.txt").read_text("utf-8").splitlines()[0]
        except (OSError, UnicodeDecodeError, ValueError, IndexError):
            raise ContractError("c2_ledger_shape", f"native evidence for {attempt} is unreadable") from None
        _validate_c2_usage_shape(usage, reserve["route"]["transport"], attempt)
        prepared = estimate_tokens(prompt)
        declared = reserve.get("prepared_input_estimate")
        reserved_input = reserve.get("reserved", {}).get("input_tokens")
        if (not isinstance(declared, int) or isinstance(declared, bool) or prepared != declared
                or not isinstance(reserved_input, int) or isinstance(reserved_input, bool)
                or prepared > reserved_input):
            raise ContractError("c2_prompt_reservation",
                                f"{attempt}: measured {prepared}, declared {declared}, reserved {reserved_input}")
        expected_outcome = "ok" if code == "0" and text is not None else "transport_failure"
        if result.get("outcome") != expected_outcome or result.get("usage") != usage \
                or result.get("native_visible_calls") != 1:
            raise ContractError("c2_ledger_shape", f"result {attempt} does not match native evidence")
        if (result["outcome"] == "ok" and reserve["route"].get("transport") != "rwh"
                and usage.get("known") is not True):
            raise ContractError("c2_unknown_usage", f"non-Muse result {attempt} has unknown usage")

    if len(open_attempts) > 1:
        raise ContractError("c2_ledger_shape", "more than one open C2 reservation")
    if open_attempts:
        last_open = reserve_indices[open_attempts[0]]
        if any(index > last_open and entry.get("type") == "reserve" for index, entry in
               enumerate(lines[prefix_len:], prefix_len)):
            raise ContractError("c2_ledger_shape", "open reservation is not the current bounded tail")
    for key, entry in slots.items():
        if entry["status"] == NOT_DISPATCHED:
            if key in by_key:
                raise ContractError("c2_ledger_shape", f"not-dispatched slot {key} has a reservation")
            continue
        final = entry["final"]
        reserve = reserves.get(final)
        result = results.get(final)
        if reserve is None or result is None:
            raise ContractError("c2_ledger_shape", f"slot {key} final {final} has no completed result")
        own_reservations = by_key.get(key, [])
        binding_mismatch = (
            reserve["slot_key"] != key
            or not own_reservations
            or final != own_reservations[-1]["attempt"]
            or final in final_attempt_slots
        )
        if binding_mismatch:
            owner = reserve["slot_key"]
            prior = final_attempt_slots.get(final)
            raise ContractError("c2_ledger_shape", f"slot {key} final {final} is not its own unique terminal result "
                                f"(reserve={owner}, prior={prior})")
        if result["outcome"] == "interrupted":
            raise ContractError("c2_ledger_shape", f"slot {key} is backed by an interruption")
        if entry["status"] == "valid" and result["outcome"] != "ok":
            raise ContractError("c2_ledger_shape", f"valid slot {key} requires a successful ok result")
        final_attempt_slots[final] = key

    # Completed local records must belong to one finite execution span.  The
    # only intentionally unpaired shape is a single current open reservation:
    # the next run converts it to an interrupted result and closes it with its
    # own stop/session/execution records.
    for entry in lines[prefix_len:]:
        kind = entry.get("type")
        if kind in ("decision", "execution"):
            continue
        if covered_by_execution(entry):
            continue
        if kind == "reserve" and entry.get("attempt") in open_attempts:
            continue
        raise ContractError("c2_session_completeness", f"local {kind} record is outside a complete execution")

    # A completed local result must either be the unique terminal result of one
    # local slot, or be the failed predecessor of the one bounded retry that
    # owns that slot.  Interrupted results are only admissible when the
    # executor recorded its fail-closed stop disposition.  Without this
    # reverse binding, a successful native result can be charged and reported
    # while the slot remains absent, then be silently rerun on resume.
    for attempt, result in results.items():
        if attempt in final_attempt_slots:
            continue
        if result["outcome"] == "interrupted":
            if "interrupted_attempt" not in stop_codes:
                raise ContractError("c2_ledger_shape",
                                    f"interrupted {attempt} lacks a fail-closed stop disposition")
            continue
        if result["outcome"] == "transport_failure" and len(retry_children.get(attempt, [])) == 1:
            continue
        raise ContractError("c2_ledger_shape", f"result {attempt} has no unique terminal slot final")

    for start, end, execution, _session in execution_spans:
        span = [entry for entry in lines[prefix_len:]
                if isinstance(entry.get("seq"), int) and start <= entry["seq"] <= end]
        has_stop = any(entry.get("type") == "stop" for entry in span)
        if (execution["status"] == "stopped") != has_stop:
            raise ContractError("c2_session_completeness", f"execution {execution['execution_id']} stop status is unbound")
        if any(entry.get("type") == "result" and entry.get("outcome") == "interrupted" for entry in span) \
                and execution["status"] != "stopped":
            raise ContractError("c2_session_completeness", f"execution {execution['execution_id']} interrupted without stop")


def _validate_c2_cumulative_pools(lines: list[dict[str, Any]]) -> dict[str, Any]:
    """Apply the finite cumulative C2 pools to imported and local ledger charges.

    ``tally`` is the production accounting path used for dispatch and reports: it
    carries the imported total once, keeps a whole reservation for unknown or
    unfinished attempts, replaces known usage, and applies Muse lower-bound
    accounting.  Reusing it here keeps restore admission from accepting a tail
    that the live path would eventually report over the historical pools.
    """

    state = tally(lines)
    for field in ("attempts", "input_tokens", "output_tokens", "operator_seconds"):
        amount = state[field]
        cap = C2_POOLS[field]
        if not isinstance(amount, int) or isinstance(amount, bool) or amount < 0:
            raise ContractError("c2_cumulative_accounting_unknown", f"{field}: {amount!r}")
        if amount > cap:
            raise ContractError("c2_cumulative_pool_exhausted", f"{field}: {amount} > {cap}")
    return state


def _original_prompt_sha(root: Path, attempt: str) -> str:
    ledger = Ledger(root, sha256_bytes((root / "manifest.json").read_bytes()))
    reserves = [entry for entry in ledger.lines if entry["type"] == "reserve" and entry["attempt"] == attempt]
    if len(reserves) != 1:
        raise ContractError("parent_evidence_missing", f"{attempt}: reserve")
    return reserves[0]["prompt_sha256"]


def verify_c2_parents(c1: Path, c1_sha: str, c1_ledger_sha: str, original: Path, original_sha: str,
                     original_ledger_sha: str, frozen: Path) -> dict[str, Any]:
    """Verify exactly the stopped original plus its one stopped C1 repair, without writing either root."""

    original_found = verify_parent(original, original_sha, frozen, original_ledger_sha)
    original_manifest = original_found["manifest"]
    _historical_route_check(original_manifest)
    _, c1_manifest = _read_pinned_manifest(c1, c1_sha, "c1_manifest_missing", "c1_manifest_hash_mismatch")
    if c1.resolve() == original.resolve():
        raise ContractError("c2_parent_reused", "C1 and original roots must be distinct")
    if c1_manifest.get("schema") != "pilot-t1-manifest/1+continuation" or "continuation" not in c1_manifest \
            or "c2_continuation" in c1_manifest:
        raise ContractError("c3_chain_unsupported", "C2 accepts one stopped C1, not a general chain")
    _historical_route_check(c1_manifest, "c1_route_drift")
    if _plan_binding(c1_manifest) != _plan_binding(original_manifest):
        raise ContractError("c1_manifest_drift", "C1 must retain the original plan and roster")
    link = c1_manifest["continuation"]
    if link.get("parent_root") != str(original.resolve()) or link.get("parent_manifest_sha256") != original_sha \
            or link.get("parent_ledger_sha256") != original_ledger_sha:
        raise ContractError("c1_parent_binding_mismatch", "C1 is not the pinned original continuation")
    try:
        c1_ledger_bytes = (c1 / "ledger.jsonl").read_bytes()
    except OSError:
        raise ContractError("c1_ledger_missing", str(c1 / "ledger.jsonl")) from None
    if sha256_bytes(c1_ledger_bytes) != c1_ledger_sha:
        raise ContractError("c1_ledger_hash_mismatch", str(c1 / "ledger.jsonl"))
    c1_ledger = Ledger(c1, c1_sha)
    c1_lines, c1_state = c1_ledger.lines, tally(c1_ledger.lines)
    if not c1_state["stopped"]:
        raise ContractError("c1_not_stopped", "C2 requires the accepted stopped C1")
    if c1_state["open"]:
        raise ContractError("c1_open_reservation", str(sorted(c1_state["open"])))
    imports = [entry for entry in c1_lines if entry["type"] == "import"]
    decisions = [entry for entry in c1_lines if entry["type"] == "decision"]
    sessions = [entry for entry in c1_lines if entry["type"] == "session"]
    if len(imports) != 1 or len(decisions) != 1 or len(sessions) != 1:
        raise ContractError("c1_shape_unsupported", "expected one import, decision and session")
    if imports[0] != c1_lines[1] or imports[0]["carried"] != original_found["carried"]:
        raise ContractError("c1_carry_mismatch", "C1 did not carry the original charge exactly once")
    decision = decisions[0]
    try:
        decision_bytes = Path(decision["path"]).read_bytes()
    except (KeyError, OSError):
        raise ContractError("c1_decision_missing", "C1 decision evidence is unreadable") from None
    if sha256_bytes(decision_bytes) != decision.get("sha256") \
            or f"{DECISION_MARKER} {c1_sha}" not in decision_bytes.decode("utf-8", "replace"):
        raise ContractError("c1_decision_invalid", "C1 decision is not bound to the pinned C1 manifest")
    if decision.get("sha256") == c1_manifest.get("owner_provenance", {}).get("sha256"):
        raise ContractError("c1_decision_invalid", "C1 reused the original provenance")
    imported = original_found["imported"]
    if link.get("imported_slots") != imported:
        raise ContractError("c1_import_mismatch", "C1 imported slots differ from the original")
    for item in imported.values():
        if _file_sha(c1 / "artifacts" / item["unit"], "c1_imported_unit_missing") != item["unit_sha256"]:
            raise ContractError("c1_imported_unit_changed", item["unit"])
    original_failed = original_found["transport_failed"]
    if link.get("transport_failed_slots") != original_failed:
        raise ContractError("c1_failure_binding_mismatch", "C1 failure map differs from the original")
    reserves = [entry for entry in c1_lines if entry["type"] == "reserve"]
    results = [entry for entry in c1_lines if entry["type"] == "result"]
    if set(c1_state["done"]) != set(imported) or len(reserves) != len(original_failed) \
            or len(results) != len(original_failed):
        raise ContractError("c1_shape_unsupported", "C1 contains an extra or missing observed slot")
    c1_failed: dict[str, str] = {}
    for key, original_attempt in original_failed.items():
        matching = [entry for entry in reserves if entry.get("slot_key") == key]
        if len(matching) != 1:
            raise ContractError("c1_failure_binding_mismatch", key)
        reserve = matching[0]
        attempt = reserve["attempt"]
        role = key.split("/")[1]
        if attempt != f"{original_attempt}.c1" or reserve.get("retry_of") != original_attempt \
                or reserve.get("route") != original_manifest["routes"][role] \
                or reserve.get("prompt_sha256") != _original_prompt_sha(original, original_attempt):
            raise ContractError("c1_failure_binding_mismatch", attempt)
        matching_result = [entry for entry in results if entry.get("attempt") == attempt]
        if len(matching_result) != 1 or matching_result[0].get("outcome") != "transport_failure" \
                or matching_result[0].get("usage") != {"known": False, "input_tokens": None, "output_tokens": None} \
                or matching_result[0].get("native_visible_calls") != 1:
            raise ContractError("c1_failure_shape_unsupported", attempt)
        native = c1 / "native" / attempt
        if not _confirmed_no_output(native):
            raise ContractError("c1_failed_slot_has_output", attempt)
        if _file_sha(native / "prompt.txt", "c1_evidence_missing") != reserve["prompt_sha256"]:
            raise ContractError("c1_evidence_tampered", f"{attempt}: prompt")
        c1_failed[key] = attempt
    if c1_state["stopped"] != "unknown_usage":
        raise ContractError("c1_stop_unsupported", str(c1_state["stopped"]))
    expected = dict(original_found["carried"])
    for reserve in reserves:
        expected["attempts"] += 1
        expected["input_tokens"] += reserve["reserved"]["input_tokens"]
        expected["output_tokens"] += reserve["reserved"]["output_tokens"]
        expected["native_visible_calls"] += 1
        expected["muse_requests"] += reserve["route"]["transport"] == "rwh"
    expected["operator_seconds"] += sessions[0]["seconds"]
    for field in ("attempts", "input_tokens", "output_tokens", "operator_seconds", "native_visible_calls",
                  "muse_requests"):
        if c1_state[field] != expected[field]:
            raise ContractError("c1_carry_mismatch", field)
    return {"original": original_found, "original_manifest": original_manifest, "c1_manifest": c1_manifest,
            "c1_ledger": c1_ledger, "c1_state": c1_state, "c1_ledger_sha256": c1_ledger_sha,
            "c1_ledger_head": c1_ledger.head, "imported": imported, "c1_failed": c1_failed,
            "c1_decision_sha256": decision["sha256"]}


def prepare_c2(root: Path, c1: Path, c1_sha: str, c1_ledger_sha: str, original: Path, original_sha: str,
               original_ledger_sha: str, frozen: Path) -> dict[str, Any]:
    """Create only a preregistered C2 child; no decision or provider dispatch is performed."""

    if root.exists():
        raise ContractError("output_root_used", f"{root}: a previously used root never restarts its budget")
    if root.resolve() in {c1.resolve(), original.resolve()}:
        raise ContractError("c2_parent_reused", "the original and C1 roots are never reused")
    amendment = load_c2_amendment()
    found = verify_c2_parents(c1.resolve(), c1_sha, c1_ledger_sha, original.resolve(), original_sha,
                              original_ledger_sha, frozen)
    routes = _c2_routes(found["c1_manifest"])
    manifest, derived = _derive_c2_manifest(found, c1, c1_sha, c1_ledger_sha, original, original_sha,
                                             original_ledger_sha, amendment, routes, now())
    remaining = derived["remaining"]
    carried = derived["carried"]
    headroom = derived["headroom"]
    remaining_keys = derived["remaining_keys"]
    root.mkdir(parents=True)
    (root / "artifacts").mkdir()
    for name, data in found["original"]["units"].items():
        (root / "artifacts" / name).write_bytes(data)
    body = json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True).encode() + b"\n"
    (root / "manifest.json").write_bytes(body)
    ledger = Ledger(root, sha256_bytes(body), create=True)
    ledger.append({"type": "import", "original_manifest_sha256": original_sha, "original_ledger_sha256": original_ledger_sha,
                   "c1_manifest_sha256": c1_sha, "c1_ledger_sha256": c1_ledger_sha, "carried": carried, "at": now()})
    for key, item in found["imported"].items():
        ledger.append({"type": "slot", "slot_key": key, "status": "valid", "code": "imported_from_c1",
                       "final": item["parent_attempt"], "imported": True, "label_claim": None})
    return {"root": str(root), "manifest_sha256": sha256_bytes(body), "amendment": amendment,
            "original_manifest_sha256": original_sha, "original_ledger_sha256": original_ledger_sha,
            "c1_manifest_sha256": c1_sha, "c1_ledger_sha256": c1_ledger_sha, "carried": carried,
            "imported_slots": sorted(found["imported"]), "transport_failed_slots": found["c1_failed"],
            "remaining_slots": len(remaining_keys), "remaining_planned_reservation": remaining,
            "headroom_after_carry": headroom, "decision": "required; not granted by prepare",
            "live_calls_made": 0}


def prepare_continuation(root: Path, parent: Path, parent_sha: str, ledger_sha: str, frozen: Path
                         ) -> dict[str, Any]:
    if root.exists():
        raise ContractError("output_root_used", f"{root}: a previously used root never restarts its budget")
    if root.resolve() == parent.resolve():
        raise ContractError("output_root_used", "the parent root is never reused")
    found = verify_parent(parent, parent_sha, frozen, ledger_sha)
    manifest = dict(found["manifest"])
    remaining_keys = [f"{c}/{r}/{s}" for c, r, s in manifest["slots"] if f"{c}/{r}/{s}" not in found["imported"]]
    remaining = {f: sum(manifest["slot_reservations"][k][f] for k in remaining_keys)
                 for f in ("input_tokens", "output_tokens")}
    headroom = {f: POOLS[f] - found["carried"][f] for f in ("input_tokens", "output_tokens", "attempts",
                                                           "operator_seconds")}
    manifest.update({
        "schema": "pilot-t1-manifest/1+continuation", "created_at": now(),
        "continuation": {
            "parent_root": str(parent.resolve()), "parent_manifest_sha256": parent_sha,
            "parent_ledger_sha256": found["ledger_sha256"], "parent_ledger_head": found["ledger_head"],
            "parent_stop": found["stop"], "carried": found["carried"], "imported_slots": found["imported"],
            "transport_failed_slots": found["transport_failed"],
            "remaining_slots": len(remaining_keys), "remaining_planned_reservation": remaining,
            "headroom_after_carry": headroom,
            "decision": {"status": "required", "marker": DECISION_MARKER,
                         "rule": "a separate owner decision naming this manifest digest; the parent owner "
                                 "provenance alone is prior authority and is refused"},
            "pools": "historical T1 pools, cumulative with the parent; no reset, no increase, no T2/T3"}})
    for field in ("input_tokens", "output_tokens"):
        if remaining[field] > headroom[field]:
            raise ContractError("planned_reservation_over_pool", f"{field}: {remaining[field]} > {headroom[field]}")
    if len(remaining_keys) > headroom["attempts"]:
        raise ContractError("planned_reservation_over_pool", f"attempts: {len(remaining_keys)}")
    root.mkdir(parents=True)
    (root / "artifacts").mkdir()
    for name, data in found["units"].items():
        (root / "artifacts" / name).write_bytes(data)
    body = json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True).encode() + b"\n"
    (root / "manifest.json").write_bytes(body)
    ledger = Ledger(root, sha256_bytes(body), create=True)
    ledger.append({"type": "import", "parent_manifest_sha256": parent_sha,
                   "parent_ledger_sha256": found["ledger_sha256"], "carried": found["carried"], "at": now()})
    for key, item in found["imported"].items():
        ledger.append({"type": "slot", "slot_key": key, "status": "valid", "code": "imported_from_parent",
                       "final": item["parent_attempt"], "imported": True, "label_claim": None})
    return {"root": str(root), "manifest_sha256": sha256_bytes(body), "parent_manifest_sha256": parent_sha,
            "parent_ledger_sha256": found["ledger_sha256"], "carried": found["carried"],
            "imported_slots": sorted(found["imported"]), "transport_failed_slots": found["transport_failed"],
            "remaining_slots": len(remaining_keys), "remaining_planned_reservation": remaining,
            "headroom_after_carry": headroom, "decision": "required; not granted by prepare",
            "live_calls_made": 0}


# --- append-only ledger ------------------------------------------------------------


class Ledger:
    """Hash-chained JSONL. Practical lock/log safety, not cryptographically trusted external accounting."""

    def __init__(self, root: Path, manifest_sha: str, create: bool = False) -> None:
        self.path, self.lines, self.head = root / "ledger.jsonl", [], pc.GENESIS
        if create:
            self.append({"type": "genesis", "manifest_sha256": manifest_sha})
            return
        try:
            raw = self.path.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            raise ContractError("ledger_missing", str(self.path)) from None
        if not raw.endswith("\n"):
            raise ContractError("ledger_corrupt", "torn final line")
        for seq, line in enumerate(raw.splitlines(), 1):
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                raise ContractError("ledger_corrupt", f"line {seq}") from None
            if entry.get("seq") != seq or entry.get("prev_sha256") != self.head:
                raise ContractError("ledger_corrupt", f"chain broken at {seq}")
            self.lines.append(entry)
            self.head = sha256_bytes(line.encode())
        if not self.lines or self.lines[0] != {"seq": 1, "prev_sha256": pc.GENESIS, "type": "genesis",
                                               "manifest_sha256": manifest_sha}:
            raise ContractError("ledger_manifest_mismatch", str(self.path))

    def append(self, entry: dict[str, Any]) -> dict[str, Any]:
        record = {"seq": len(self.lines) + 1, "prev_sha256": self.head, **entry}
        line = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        self.lines.append(record)
        self.head = sha256_bytes(line.encode())
        return record


def tally(lines: list[dict[str, Any]]) -> dict[str, Any]:
    """Pools consumed so far. Reservations without a result stay fully charged."""

    state = {"attempts": 0, "input_tokens": 0, "output_tokens": 0, "operator_seconds": 0, "muse_requests": 0,
             "native_visible_calls": 0, "open": {}, "done": {}, "stopped": None}
    for entry in lines:
        kind = entry["type"]
        if kind == "reserve":
            state["attempts"] += 1
            state["open"][entry["attempt"]] = entry
            state["input_tokens"] += entry["reserved"]["input_tokens"]
            state["output_tokens"] += entry["reserved"]["output_tokens"]
            state["muse_requests"] += entry["route"]["transport"] == "rwh"
        elif kind == "result":
            reserve = state["open"].pop(entry["attempt"])
            usage = entry["usage"]
            if usage["known"]:  # release the reservation, charge observed usage
                for field in ("input_tokens", "output_tokens"):
                    state[field] += usage[field] - reserve["reserved"][field]
            elif usage.get("lower_bound"):  # Muse: keep the reservation unless the lower bound exceeds it
                for field in ("input_tokens", "output_tokens"):
                    if isinstance(usage[field], int):
                        state[field] += max(0, usage[field] - reserve["reserved"][field])
            state["native_visible_calls"] += entry["native_visible_calls"]
        elif kind == "slot":
            state["done"][entry["slot_key"]] = entry
        elif kind == "session":
            state["operator_seconds"] += entry["seconds"]
        elif kind == "stop":
            state["stopped"] = entry["code"]
        elif kind == "import":  # a continuation carries every parent charge; nothing is released
            for field in ("attempts", "input_tokens", "output_tokens", "operator_seconds", "native_visible_calls",
                          "muse_requests"):
                state[field] += entry["carried"][field]
    return state


# --- native transports -----------------------------------------------------------


def command(route: dict[str, Any], prompt_file: Path, out: Path) -> tuple[list[str], bytes | None]:
    """Exact argv per route. Tools are disabled or read-only; the prompt goes on stdin where possible.
    `isolation` gives the env override and cwd each route must be dispatched with."""

    binary, model, effort = route["binary"], route["model_id"], route["effort"]
    prompt = prompt_file.read_bytes()
    if route["transport"] == "claude":
        return [binary, "-p", "--model", model, "--effort", effort, "--output-format", "json", "--tools", "",
                "--no-session-persistence", "--strict-mcp-config", "--setting-sources", "",
                "--system-prompt", CLAUDE_SYSTEM_PROMPT, "--disable-slash-commands"], prompt
    if route["transport"] == "codex":
        return [binary, "exec", "-m", model, "-c", f'model_reasoning_effort="{effort}"', "--sandbox", "read-only",
                "--skip-git-repo-check", "--ephemeral", "--json", "-o", str(out / "last_message.txt"), "-"], prompt
    if route["transport"] == "gemini":
        return [binary, "-m", model, "-o", "json", "--approval-mode", "plan", "-p", prompt.decode()], None
    bundle = out / "bundle"
    bundle.mkdir()
    repo = Path(__file__).resolve().parents[1]
    head = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=False).stdout.strip()
    (bundle / "bundle.json").write_text(json.dumps({
        "version": 1, "id": out.name, "role": "developer", "goals": [], "skills": [],
        "task": "Do not inspect files, run tools or modify anything. Answer the request below in your final "
                "response only.\n\n" + prompt.decode(), "workspace": {"repo": str(repo), "ref": head}}), "utf-8")
    return [binary, "run", "--bundle", str(bundle), "--out", str(out / "rwh"), "--provider", "muse", "--model", model,
            "--effort", effort, "--max-model-steps", str(MUSE_STEPS), "--timeout", "2m", "--backend", "seatbelt",
            "--bash-network=false"], None


def isolation(route: dict[str, Any], out: Path, sandbox: Path) -> tuple[dict[str, str], Path]:
    """(env override, cwd) of one dispatch. Claude and Gemini run in an empty task-owned dir outside the repo."""

    if route["transport"] == "claude":
        return dict(CLAUDE_ENV), Path(tempfile.mkdtemp(prefix=f"pilot-t1-{out.name}-"))
    if route["transport"] == "gemini":
        cwd = Path(tempfile.mkdtemp(prefix=f"pilot-t1-{out.name}-"))
        return gemini_isolation(out), cwd
    return {}, sandbox


def parse_native(transport: str, out: Path, stdout: bytes) -> tuple[str | None, dict[str, Any]]:
    """(response text, usage). Any field that is absent leaves usage unknown, never zero."""

    unknown: dict[str, Any] = {"known": False, "input_tokens": None, "output_tokens": None}
    try:
        if transport == "claude":
            data = json.loads(stdout)
            u = data["usage"]
            usage = {"known": True, "input_tokens": _native_count(u["input_tokens"])
                     + _native_count(u.get("cache_read_input_tokens", 0))
                     + _native_count(u.get("cache_creation_input_tokens", 0)),
                     "output_tokens": _native_count(u["output_tokens"]),
                     "list_price_usd_telemetry": data.get("total_cost_usd")}
            return (None if data.get("is_error") else data["result"]), usage
        if transport == "codex":
            usage = unknown
            for line in stdout.decode().splitlines():
                event = json.loads(line)
                if event.get("type") == "turn.completed":
                    u = event["usage"]  # input_tokens already includes cached input; reasoning counted once
                    usage = {"known": True, "input_tokens": _native_count(u["input_tokens"]),
                             "output_tokens": _native_count(u["output_tokens"])
                             + _native_count(u.get("reasoning_output_tokens", 0))}
            text = (out / "last_message.txt").read_text("utf-8")
            # A zero exit plus numeric usage is not a Codex final by itself.  Keep
            # the native envelope as a transport failure when the final is empty
            # or whitespace-only so fresh dispatch and C2 restore derive the same
            # non-success outcome.
            return (text if text.strip() else None), usage
        if transport == "gemini":
            data = json.loads(stdout)
            tokens = [m["tokens"] for m in data["stats"]["models"].values()]
            usage = {"known": True, "input_tokens": sum(_native_count(t["prompt"]) for t in tokens),
                     "output_tokens": sum(_native_count(t["candidates"])
                                           + _native_count(t.get("thoughts", 0)) for t in tokens)}
            return data["response"], usage
        report = json.loads((out / "rwh" / "report.json").read_bytes())
        t = report.get("tokens") or {}
        for field in ("inputTokens", "outputTokens", "reasoningOutputTokens"):
            if field in t and t[field] is not None:
                _native_count(t[field])
        usage = {"known": False, "lower_bound": True,
                 "input_tokens": t.get("inputTokens"),
                 "output_tokens": (_native_count(t["outputTokens"])
                                   + _native_count(t.get("reasoningOutputTokens", 0)))
                 if "outputTokens" in t and t["outputTokens"] is not None else None,
                 "hidden_retries": "unknown", "max_model_steps": MUSE_STEPS}
        return (report["final_message"] if report.get("status") == "completed" else None), usage
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None, dict(unknown)


def estimate_tokens(prompt: str) -> int:
    """Conservative heuristic (<= 3 UTF-8 bytes per token), never a tokenizer count."""

    return -(-len(prompt.encode()) // 3)


def strip_fence(text: str) -> bytes:
    """One outer ```json fence is removed deterministically; nothing else is repaired."""

    body = text.strip()
    if body.startswith("```") and body.endswith("```") and body.count("```") == 2:
        body = body.split("\n", 1)[1].rsplit("```", 1)[0] if "\n" in body else body
    return body.encode()


def mutate(source: str, inventory: dict[str, Any], kind: str, numbers: Any
           ) -> tuple[str, str, list[str]] | None:
    """(damaged output, damaged source quote, damaged fact ids) or None when the source admits no such damage.

    delete_fact removes the first inventory quote that occurs once; alter_number adds 1 to the first numeric
    token of the first quote that has one. Damage is deterministic and recorded, never model-chosen."""

    facts = inventory["facts"]
    for fact in facts:
        quote = fact["source_quote"]
        if source.count(quote) != 1:
            continue
        if kind == "delete_fact":
            output = re.sub(r"[ \t]{2,}", " ", source.replace(quote, "", 1)).strip()
            if not output:
                continue
            return output, quote, sorted({f["id"] for f in facts if f["source_quote"] == quote})
        match = re.search(r"\d+", quote)
        if match is None:
            continue
        altered = quote[:match.start()] + str(int(match.group()) + 1) + quote[match.end():]
        token = numbers(match.group())
        ids = sorted({f["id"] for f in facts if f["source_quote"] == quote
                      and token & numbers(" ".join(str(v) for v in f["source_facts"].values()))}
                     or {f["id"] for f in facts if f["source_quote"] == quote})
        return source.replace(quote, altered, 1), quote, ids
    return None


# --- executor --------------------------------------------------------------------


class Run:
    def __init__(self, root: Path, frozen: Path, manifest_sha: str, provenance: Path,
                 decision: Path | None = None, decision_kind: str = "continuation") -> None:
        try:
            body = (root / "manifest.json").read_bytes()
        except OSError:
            raise ContractError("manifest_missing", str(root)) from None
        if sha256_bytes(body) != manifest_sha:
            raise ContractError("manifest_hash_mismatch", str(root))
        self.root, self.manifest = root, json.loads(body)
        if read_provenance(provenance)["sha256"] != self.manifest["owner_provenance"]["sha256"]:
            raise ContractError("owner_provenance_mismatch", "differs from the frozen provenance")
        self.frame, self.evaluator = cc.load_frozen(frozen), pp.load_evaluator(frozen)
        if {k: self.frame["hashes"][k] for k in self.frame["hashes"]} != {
                k: self.manifest["digests"][k] for k in self.frame["hashes"]}:
            raise ContractError("frozen_hash_mismatch", "frame differs from manifest")
        for role, route in self.manifest["routes"].items():
            if resolve_binary(route["transport"]) != route["binary"]:
                raise ContractError("transport_binary_changed", role)
        self.ledger = Ledger(root, manifest_sha)
        self.retry_of: dict[str, str] = {}
        self.retry_suffix = ".c1"
        if "c2_continuation" in self.manifest:
            self.open_c2_continuation(frozen, manifest_sha, decision, decision_kind)
        elif "continuation" in self.manifest:
            self.open_continuation(frozen, manifest_sha, decision)
        elif decision is not None:
            raise ContractError("continuation_decision_unexpected", "this root is not a continuation")

    def open_continuation(self, frozen: Path, manifest_sha: str, decision: Path | None) -> None:
        link = self.manifest["continuation"]
        try:
            found = verify_parent(Path(link["parent_root"]), link["parent_manifest_sha256"], frozen,
                                  link["parent_ledger_sha256"])
        except ContractError as error:
            raise ContractError("parent_changed_since_prepare", f"{link['parent_root']}: {error}") from None
        if (found["carried"], found["imported"]) != (link["carried"], link["imported_slots"]):
            raise ContractError("parent_changed_since_prepare", link["parent_root"])
        imports = [e for e in self.ledger.lines if e["type"] == "import"]
        if len(imports) != 1 or self.ledger.lines[1] != imports[0] or imports[0]["carried"] != link["carried"]:
            raise ContractError("continuation_carry_mismatch", "ledger import differs from the parent charges")
        for item in link["imported_slots"].values():
            if _file_sha(self.root / "artifacts" / item["unit"], "imported_unit_missing") != item["unit_sha256"]:
                raise ContractError("imported_unit_changed", item["unit"])
        if decision is None:
            raise ContractError("continuation_decision_missing", "a separate owner decision is required")
        text = decision.read_bytes()
        if sha256_bytes(text) == self.manifest["owner_provenance"]["sha256"] or \
                f"{DECISION_MARKER} {manifest_sha}" not in text.decode("utf-8", "replace"):
            raise ContractError("continuation_decision_unbound", "prior-only authority or not bound to this root")
        recorded = [e["sha256"] for e in self.ledger.lines if e["type"] == "decision"]
        if recorded and recorded[0] != sha256_bytes(text):
            raise ContractError("continuation_decision_changed", "differs from the recorded decision")
        if not recorded:
            self.ledger.append({"type": "decision", "path": str(decision.resolve()), "sha256": sha256_bytes(text),
                                "at": now()})
        self.retry_of = dict(link["transport_failed_slots"])

    def open_c2_continuation(self, frozen: Path, manifest_sha: str, decision: Path | None,
                             decision_kind: str) -> None:
        if decision is None:
            raise ContractError("c2_decision_missing", "a separate C2 decision is required")
        if decision_kind != "c2":
            raise ContractError("c2_decision_required", "C2 requires --c2-decision; the C1 option is not authority")
        amendment = load_c2_amendment()
        if self.manifest.get("amendment") != amendment:
            raise ContractError("c2_amendment_mismatch", "manifest is not bound to the reviewed amendment")
        link = self.manifest.get("c2_continuation")
        if not isinstance(link, dict):
            raise ContractError("c2_manifest_lineage_drift", "C2 continuation binding is missing")
        try:
            found = verify_c2_parents(Path(link["c1_root"]), link["c1_manifest_sha256"],
                                      link["c1_ledger_sha256"], Path(link["original_root"]),
                                      link["original_manifest_sha256"], link["original_ledger_sha256"], frozen)
        except ContractError as error:
            raise ContractError("c2_parent_changed_since_prepare", f"{link.get('c1_root')}: {error}") from None
        expected_routes = _c2_routes(found["c1_manifest"])
        if self.manifest.get("routes") != expected_routes:
            raise ContractError("c2_route_drift", "only the governed max editor release and L1 substitution are allowed")
        expected_manifest, derived = _derive_c2_manifest(
            found, Path(link["c1_root"]), link["c1_manifest_sha256"], link["c1_ledger_sha256"],
            Path(link["original_root"]), link["original_manifest_sha256"], link["original_ledger_sha256"],
            amendment, expected_routes, self.manifest.get("created_at", ""))
        _validate_c2_manifest(self.manifest, expected_manifest)
        if link.get("c1_ledger_head") != found["c1_ledger_head"] or link.get("carried") != derived["carried"]:
            raise ContractError("c2_carry_mismatch", "C2 carry differs from the pinned C1 ledger")
        prefix_len = _c2_import_prefix(found, link, self.ledger.lines)
        _validate_c2_tail(self.root, self.manifest, link, self.ledger.lines, prefix_len)
        _validate_c2_cumulative_pools(self.ledger.lines)
        for item in link["imported_slots"].values():
            if _file_sha(self.root / "artifacts" / item["unit"], "imported_unit_missing") != item["unit_sha256"]:
                raise ContractError("imported_unit_changed", item["unit"])
        try:
            text = decision.read_bytes()
            decoded = text.decode("utf-8", "strict")
        except (OSError, UnicodeDecodeError):
            raise ContractError("c2_decision_unreadable", str(decision)) from None
        digest = sha256_bytes(text)
        if digest in (self.manifest["owner_provenance"]["sha256"], found["c1_decision_sha256"]) \
                or f"{C2_DECISION_MARKER} {manifest_sha}" not in decoded:
            raise ContractError("c2_decision_unbound", "prior provenance/C1 marker or wrong C2 manifest")
        recorded = [entry["sha256"] for entry in self.ledger.lines if entry["type"] == "decision"]
        if recorded and recorded[0] != digest:
            raise ContractError("c2_decision_changed", "differs from the recorded C2 decision")
        if not recorded:
            self.ledger.append({"type": "decision", "path": str(decision.resolve()), "sha256": digest, "at": now()})
        self.retry_of = dict(link["transport_failed_slots"])
        self.retry_suffix = ".c2"

    def load(self, name: str) -> Any:
        path = self.root / "artifacts" / name
        return json.loads(path.read_text("utf-8")) if path.exists() else None

    def save(self, name: str, value: Any) -> None:
        path = self.root / "artifacts" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2), "utf-8")

    def stop(self, code: str, detail: str) -> None:
        self.ledger.append({"type": "stop", "code": code, "detail": detail, "at": now()})
        raise ContractError(code, detail)

    def _c2_pool_error(self) -> ContractError | None:
        """Return a post-charge C2 refusal without mutating the ledger."""

        if "c2_continuation" not in self.manifest:
            return None
        try:
            _validate_c2_cumulative_pools(self.ledger.lines)
        except ContractError as error:
            return error
        return None

    def _append_c2_stop(self, error: ContractError) -> dict[str, Any]:
        """Persist a C2 post-charge refusal before the final execution marker."""

        return self.ledger.append({"type": "stop", "code": error.code, "detail": error.detail, "at": now()})

    def prompt(self, cell: str, role: str, slot: str) -> tuple[str | None, str | None, str | None, str | None]:
        """(prompt, document text, doc id, not-dispatched reason)."""

        if role == "preservation_auditor":
            return self.audit_prompt(cell, slot)
        unit = self.load(f"unit-{cell}.json")
        if role == "author":
            seed = {"cell": cell, "language": cell[:2], "violating_text": "-", "compliant_text": "+",
                    "violation_note": "."}
            return pp.build_prompt(self.frame, self.evaluator, seed, role, slot, SALT), None, None, None
        if unit is None:
            return None, None, None, "dependency_failed:author"
        if role == "oracle" and slot.startswith("out-"):
            text = self.load(f"edit-{cell}-{slot[4:]}.json")
            if text is None:
                return None, None, None, f"dependency_failed:editor/{slot[4:]}"
            return pp.build_output_oracle_prompt(self.frame, cell, text, SALT), text, pp.document_id(text, SALT), None
        prompt = pp.build_prompt(self.frame, self.evaluator, unit, role, slot, SALT)
        if role == "editor":
            return prompt, None, None, None
        text = unit["violating_text" if slot[-1] == "v" else "compliant_text"]
        return prompt, text, pp.document_id(text, SALT), None

    # --- preservation audit and controls (frozen evaluator builder/validator, unchanged) ---

    def audit_frame(self, source: str) -> tuple[Any, Any]:
        """Trap-free pilot frame for the frozen evaluator: no seeded traps, so its trap-count and
        source-admission checks are vacuous by construction; inventory and audit checks are not."""

        manifest = SimpleNamespace(series_id="pilot-t1", trap_to_category={}, class_counts={}, trap_specs={})
        run = SimpleNamespace(
            source="<pilot-t1>", series_id="pilot-t1", run_id=pp.document_id(source, SALT), seed=SALT, topic="pilot",
            source_document=source, source_document_sha256=sha256_bytes(source.encode("utf-8")), instances=(),
            class_counts={}, document_anchors=(), document_content=(),
            source_coherence=SimpleNamespace(factual_consistent=True, arithmetic_reviewed=False,
                                             no_checkable_claims=True, arithmetic_checks=(),
                                             rationale="pilot source; not a seeded-trap corpus"))
        return manifest, run

    def audit_output(self, run: Any, text: str, context: str) -> Any:
        digest = sha256_bytes(text.encode("utf-8"))
        return self.evaluator.WholeDocumentOutput(
            run_id=run.run_id, source_document_sha256=run.source_document_sha256, text=text, output_sha256=digest,
            attempt=1, context_kind=context, context_sha256=sha256_bytes(context.encode()),
            core_sha256=self.frame["hashes"]["CORE.md"], prompt_sha256=sha256_bytes(pp.EDITOR_BASE.encode()))

    def audit_inputs(self, cell: str, slot: str) -> tuple[dict[str, Any] | None, str]:
        """(audit inputs, not-dispatched reason). Inputs are persisted so validation reuses the same bytes."""

        if cell == "fixed":
            spec = self.load(f"control-{slot}.json")
            if spec is None:
                spec = self.build_control(slot)
                self.save(f"control-{slot}.json", spec)
            if "skip" in spec:
                return None, spec["skip"]
            return spec, ""
        edit = slot[4:]
        unit, text = self.load(f"unit-{cell}.json"), self.load(f"edit-{cell}-{edit}.json")
        inventory = self.load(f"facts-{cell}-{edit[0]}.json")
        for name, value in (("author", unit), (f"editor/{edit}", text), (f"fact_inventory/{edit[0]}", inventory)):
            if value is None:
                return None, f"dependency_failed:{name}"
        source = unit["violating_text" if edit[0] == "v" else "compliant_text"]
        return {"source": source, "output": text, "inventory": inventory, "context": f"pilot-editor-{cell}-{edit}"}, ""

    def build_control(self, control: str) -> dict[str, Any]:
        """A hand-built damaged copy of a pilot source with known preservation damage."""

        language, kind = CONTROLS[control]
        for cell in self.manifest["cells"]:
            unit = self.load(f"unit-{cell}.json")
            if not cell.startswith(language) or unit is None:
                continue
            for twin, field in (("v", "violating_text"), ("t", "compliant_text")):
                inventory = self.load(f"facts-{cell}-{twin}.json")
                if inventory is None:
                    continue
                damaged = mutate(unit[field], inventory, kind, self.evaluator._numeric_tokens)
                if damaged is not None:
                    output, quote, ids = damaged
                    return {"source": unit[field], "output": output, "inventory": inventory, "kind": kind,
                            "source_cell": f"{cell}/{twin}", "damaged_quote": quote, "damaged_fact_ids": ids,
                            "context": f"pilot-control-{control}"}
        return {"skip": f"control_unbuildable:{kind}:no validated {language} inventory admits it"}

    def audit_prompt(self, cell: str, slot: str) -> tuple[str | None, str | None, str | None, str | None]:
        inputs, skip = self.audit_inputs(cell, slot)
        if inputs is None:
            return None, None, None, skip
        manifest, run = self.audit_frame(inputs["source"])
        try:
            prompt = self.evaluator.build_counterpart_audit_prompt(
                manifest, run, self.audit_output(run, inputs["output"], inputs["context"]), inputs["inventory"])
        except self.evaluator.EvaluationError as error:
            return None, None, None, f"audit_input_refused:{error}"
        core = (self.frame["dir"] / "CORE.md").read_text("utf-8")
        return pp.assert_blind(prompt, {"core": core}), None, None, None

    def audit_verdict(self, cell: str, slot: str, body: bytes) -> tuple[str, str, dict[str, Any]]:
        inputs, _ = self.audit_inputs(cell, slot)
        manifest, run = self.audit_frame(inputs["source"])
        output = self.audit_output(run, inputs["output"], inputs["context"])
        try:
            record = json.loads(body)
            checked = self.evaluator.validate_counterpart_audit(manifest, run, output, inputs["inventory"], record)
        except self.evaluator.EvaluationError as error:  # a ValueError subclass: must come first
            return "invalid", error.code, {"control": "invalid"} if cell == "fixed" else {}
        except ValueError:
            return "invalid", "malformed_json", {"control": "invalid"} if cell == "fixed" else {}
        result: dict[str, Any] = {"semantic_statuses": checked["semantic_statuses"],
                                  "introduced_contradictions": checked["introduced_contradictions"]}
        if cell == "fixed":
            damaged = set(inputs["damaged_fact_ids"])
            flagged = {f["id"] for f in record["facts"] if f["status"] in ("lost", "unresolved")}
            flagged |= {c["source_fact_id"] for c in record["introduced_contradictions"]}
            flagged |= {c["source_fact_id"] for f in record["facts"] for c in f.get("introduced_contradictions", [])}
            result["control"] = "detected" if damaged & flagged else "missed"
        return "valid", "bound", result

    def reserve(self, route: dict[str, Any], prompt: str, attempt: str, key: str, retry_of: str | None) -> None:
        state = tally(self.ledger.lines)
        reserved = dict(self.manifest["slot_reservations"][key])
        prepared = estimate_tokens(prompt)
        if prepared > reserved["input_tokens"]:
            self.stop("prepared_input_over_reservation", f"{attempt}: {prepared} > {reserved['input_tokens']}")
        if state["attempts"] + 1 > POOLS["attempts"]:
            self.stop("attempt_cap", str(state["attempts"]))
        for field, amount in reserved.items():
            if state[field] + amount > POOLS[field]:
                self.stop("token_pool_exhausted", f"{field}: {state[field]} + {amount}")
        self.ledger.append({"type": "reserve", "attempt": attempt, "slot_key": key, "retry_of": retry_of,
                            "route": route, "reserved": reserved, "prepared_input_estimate": prepared,
                            "prompt_sha256": sha256_bytes(prompt.encode()), "at": now()})

    def dispatch(self, route: dict[str, Any], prompt: str, attempt: str) -> tuple[str | None, dict[str, Any], str]:
        out = self.root / "native" / attempt
        out.mkdir(parents=True)
        (out / "prompt.txt").write_text(prompt, "utf-8")
        argv, stdin = command(route, out / "prompt.txt", out)
        sandbox = self.root / "sandbox"
        sandbox.mkdir(exist_ok=True)
        env, cwd = isolation(route, out, sandbox)
        # Gemini plan-mode acceptance was proven offline by resolve_binary at freeze and at run open (before any
        # reservation) with this same settings file shape; a dispatch-time refusal would orphan the reservation.
        (out / "isolation.json").write_text(json.dumps({"env_override_keys": sorted(env), "cwd": str(cwd)}))
        start = time.monotonic()
        try:
            proc = subprocess.run(argv, input=stdin, capture_output=True, cwd=cwd, env=dict(os.environ, **env),
                                  timeout=TIMEOUTS[route["transport"]], check=False)
            stdout, stderr, code = proc.stdout, proc.stderr, proc.returncode
        except subprocess.TimeoutExpired as error:
            stdout, stderr, code = error.stdout or b"", error.stderr or b"", "timeout"
        (out / "stdout.txt").write_bytes(stdout)
        (out / "stderr.txt").write_bytes(stderr)
        (out / "exit_code.txt").write_text(f"{code}\n{time.monotonic() - start:.1f}s\n")
        text, usage = parse_native(route["transport"], out, stdout)
        outcome = "ok" if code == 0 and text is not None else "transport_failure"
        return text, usage, outcome

    def verdict(self, cell: str, role: str, slot: str, text: str, doc: str | None, doc_id: str | None
                ) -> tuple[str, str]:
        body = strip_fence(text)
        if role == "author":
            try:
                record = json.loads(body)
            except ValueError:
                return "invalid", "malformed_json"
            fields = ("violating_text", "compliant_text", "violation_note")
            if not isinstance(record, dict) or set(record) != set(fields) \
                    or not all(isinstance(record[f], str) and record[f].strip() for f in fields):
                return "invalid", "author_shape"
            self.save(f"unit-{cell}.json", {"cell": cell, "language": cell[:2], **record})
            return "valid", "author_shape"
        if role == "editor":
            if not text.strip():
                return "invalid", "empty_output"
            self.save(f"edit-{cell}-{slot}.json", text.strip())
            return "valid", "nonempty_text"
        if role == "preservation_auditor":
            status, code, self.preservation = self.audit_verdict(cell, slot, body)
            return status, code
        unit = self.load(f"unit-{cell}.json")
        registry = {doc_id: doc}
        if unit is not None:
            registry.update({pp.document_id(unit[k], SALT): unit[k] for k in ("violating_text", "compliant_text")})
        try:
            pp.validate_evidence(VALIDATED[role], body, registry, doc_id, self.frame, self.evaluator,
                                 pp.target_key(self.frame, cell))
        except ContractError as error:
            return "invalid", error.code
        if role == "fact_inventory":
            self.save(f"facts-{cell}-{slot}.json", json.loads(body))
        return "valid", "bound"

    def run_slot(self, cell: str, role: str, slot: str) -> None:
        key = f"{cell}/{role}/{slot}"
        prompt, doc, doc_id, skip = self.prompt(cell, role, slot)
        if skip:
            entry = {"type": "slot", "slot_key": key, "status": NOT_DISPATCHED, "reason": skip}
            if cell == "fixed":
                entry["preservation"] = {"control": "unbuildable" if skip.startswith("control_unbuildable")
                                         else "not_dispatched"}
            self.ledger.append(entry)
            return
        route, retry_of, attempt = self.manifest["routes"][role], None, key.replace("/", ".")
        if key in self.retry_of:  # the parent's charged transport failure was the first try: one repaired attempt
            retry_of, attempt = self.retry_of[key], attempt + self.retry_suffix
        while True:
            self.reserve(route, prompt, attempt, key, retry_of)
            text, usage, outcome = self.dispatch(route, prompt, attempt)
            self.ledger.append({"type": "result", "attempt": attempt, "outcome": outcome, "usage": usage,
                                "native_visible_calls": 1, "hidden_retries": "unknown", "at": now()})
            muse = route["transport"] == "rwh"
            if not usage["known"] and not muse:
                self.stop("unknown_usage", f"{attempt}: whole reservation consumed; further spend stops")
            # A known failed charge is still committed before the retry decision.  In C2, stop on an
            # over-cap charge before reserve() can admit the generic retry; leave the failed attempt bound
            # to a terminal slot so the stopped ledger is structurally reopenable on the next public run.
            if outcome == "transport_failure" and retry_of is None:
                c2_error = self._c2_pool_error()
                if c2_error is not None:
                    self.preservation = {"control": "invalid"} if cell == "fixed" else {}
                    entry = {"type": "slot", "slot_key": key, "status": "invalid", "code": outcome,
                             "final": attempt, "label_claim": LABEL_CLAIM if role in VALIDATED else None}
                    if role == "preservation_auditor":
                        entry["preservation"] = self.preservation
                    self.ledger.append(entry)
                    self._append_c2_stop(c2_error)
                    raise c2_error
            if outcome == "transport_failure" and retry_of is None:
                retry_of, attempt = attempt, attempt + ".retry"
                continue
            break
        self.preservation = {"control": "invalid"} if cell == "fixed" else {}
        status, code = ("invalid", outcome) if outcome != "ok" else self.verdict(cell, role, slot, text, doc, doc_id)
        entry = {"type": "slot", "slot_key": key, "status": status, "code": code, "final": attempt,
                 "label_claim": LABEL_CLAIM if role in VALIDATED else None}
        if role == "preservation_auditor":
            entry["preservation"] = self.preservation
        self.ledger.append(entry)
        if muse and outcome != "ok":
            self.stop("muse_transport_failure", attempt)

    def execute(self, max_dispatch: int | None) -> dict[str, Any]:
        stopped = tally(self.ledger.lines)["stopped"]
        if stopped:  # refused before the lock: a stopped root stays byte-identical (no session line)
            raise ContractError("run_stopped", f"ledger stop {stopped}; no silent resume")
        lock = self.root / "run.lock"
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise ContractError("run_locked", f"{lock}: another run or a crashed run; inspect, never auto-steal")
        os.write(fd, f"{os.getpid()} {now()}\n".encode())
        os.close(fd)
        started = time.monotonic()
        state_at_start = tally(self.ledger.lines)
        open_reservation_seqs = [entry["seq"] for entry in self.ledger.lines
                                 if entry.get("type") == "reserve"
                                 and entry.get("attempt") in state_at_start["open"]]
        execution_start_seq = min(open_reservation_seqs or [len(self.ledger.lines) + 1])
        execution_id = f"execution-{execution_start_seq}"
        completed = False
        failure: ContractError | None = None
        post_session_stop: dict[str, Any] | None = None
        try:
            state = state_at_start
            if state["open"]:
                for attempt in state["open"]:
                    self.ledger.append({"type": "result", "attempt": attempt, "outcome": "interrupted",
                                        "usage": {"known": False, "input_tokens": None, "output_tokens": None},
                                        "native_visible_calls": 0, "hidden_retries": "unknown", "at": now()})
                self.stop("interrupted_attempt", f"{sorted(state['open'])}: reservation consumed; spend stops")
            if state["operator_seconds"] >= POOLS["operator_seconds"]:
                self.stop("operator_hours", str(state["operator_seconds"]))
            dispatched = 0
            for cell, role, slot in self.manifest["slots"]:
                if f"{cell}/{role}/{slot}" in state["done"]:
                    continue
                if max_dispatch is not None and dispatched >= max_dispatch:
                    break
                if state["operator_seconds"] + time.monotonic() - started >= POOLS["operator_seconds"]:
                    self.stop("operator_hours", "2h operator stop")
                self.run_slot(cell, role, slot)
                c2_error = self._c2_pool_error()
                if c2_error is not None:
                    self._append_c2_stop(c2_error)
                    raise c2_error
                dispatched += 1
            completed = True
        except ContractError as error:
            failure = error
        finally:
            session = self.ledger.append({"type": "session", "execution_id": execution_id,
                                          "seconds": int(time.monotonic() - started) + 1, "at": now()})
            if completed:
                c2_error = self._c2_pool_error()
                if c2_error is not None:
                    post_session_stop = self._append_c2_stop(c2_error)
                    failure = c2_error
                    completed = False
            self.ledger.append({"type": "execution", "execution_id": execution_id,
                                "status": "completed" if completed else "stopped",
                                "start_seq": execution_start_seq,
                                "end_seq": post_session_stop["seq"] if post_session_stop else session["seq"],
                                "session_seq": session["seq"], "at": now()})
            lock.unlink()
        if failure is not None:
            raise failure
        return report(self.ledger.lines)


def report(lines: list[dict[str, Any]]) -> dict[str, Any]:
    state = tally(lines)
    slots = state["done"]
    return {"schema": "pilot-t1-report/1", "label_claim": LABEL_CLAIM, "eligible_for_qualification": False,
            "slots_recorded": len(slots), "slots_valid": sum(s["status"] == "valid" for s in slots.values()),
            "slots_not_dispatched": sum(s["status"] == NOT_DISPATCHED for s in slots.values()),
            "attempts": state["attempts"], "attempt_cap": POOLS["attempts"], "muse_requests": state["muse_requests"],
            "muse_step_bound": state["muse_requests"] * MUSE_STEPS, "native_visible_calls": state["native_visible_calls"],
            "hidden_retries": "unknown", "input_tokens_charged": state["input_tokens"],
            "output_tokens_charged": state["output_tokens"], "operator_seconds": state["operator_seconds"],
            "usd": "not observed (subscription routes)", "stopped": state["stopped"],
            "preservation_gate": preservation_gate(slots)}


def preservation_gate(slots: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Control outcomes and unit-audit statuses, reported apart from label agreement and core effect."""

    controls = {key.split("/")[-1]: entry.get("preservation", {}).get("control", "not_dispatched")
                for key, entry in slots.items() if key.startswith("fixed/")}
    statuses = {"preserved": 0, "lost": 0, "unresolved": 0}
    audits = [e for k, e in slots.items() if "/preservation_auditor/out-" in k]
    for entry in audits:
        for status, count in entry.get("preservation", {}).get("semantic_statuses", {}).items():
            statuses[status] += count
    detected = sum(v == "detected" for v in controls.values())
    return {"controls": controls, "controls_detected": f"{detected}/{len(CONTROLS)}",
            "passed": detected == len(CONTROLS), "unit_audits_valid": f"{sum(e['status'] == 'valid' for e in audits)}"
            f"/{len(audits)}", "unit_fact_statuses": statuses,
            "meaning": "preservation gate only; not label agreement and not a core effect"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("freeze", "run"):
        sub = commands.add_parser(name)
        sub.add_argument("--root", type=Path, required=True)
        sub.add_argument("--frozen", type=Path, required=True)
        sub.add_argument("--owner-provenance", type=Path, required=True)
        if name == "run":
            sub.add_argument("--manifest-sha256", required=True)
            sub.add_argument("--max-dispatch", type=int)
            sub.add_argument("--continuation-decision", type=Path)
            sub.add_argument("--c2-decision", type=Path)
    sub = commands.add_parser("prepare-continuation")
    sub.add_argument("--root", type=Path, required=True)
    sub.add_argument("--parent-root", type=Path, required=True)
    sub.add_argument("--parent-manifest-sha256", required=True)
    sub.add_argument("--parent-ledger-sha256", required=True)
    sub.add_argument("--frozen", type=Path, required=True)
    sub = commands.add_parser("prepare-c2")
    sub.add_argument("--root", type=Path, required=True)
    sub.add_argument("--c1-root", type=Path, required=True)
    sub.add_argument("--c1-manifest-sha256", required=True)
    sub.add_argument("--c1-ledger-sha256", required=True)
    sub.add_argument("--original-root", type=Path, required=True)
    sub.add_argument("--original-manifest-sha256", required=True)
    sub.add_argument("--original-ledger-sha256", required=True)
    sub.add_argument("--frozen", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "run" and args.continuation_decision is not None and args.c2_decision is not None:
            raise ContractError("decision_ambiguous", "choose one continuation decision option")
        if args.command == "freeze":
            result = freeze(args.root.resolve(), args.frozen, args.owner_provenance)
        elif args.command == "prepare-continuation":
            result = prepare_continuation(args.root.resolve(), args.parent_root.resolve(),
                                          args.parent_manifest_sha256, args.parent_ledger_sha256, args.frozen)
        elif args.command == "prepare-c2":
            result = prepare_c2(args.root.resolve(), args.c1_root.resolve(), args.c1_manifest_sha256,
                                args.c1_ledger_sha256, args.original_root.resolve(), args.original_manifest_sha256,
                                args.original_ledger_sha256, args.frozen)
        else:
            decision = args.c2_decision or args.continuation_decision
            decision_kind = "c2" if args.c2_decision is not None else "continuation"
            run = Run(args.root.resolve(), args.frozen, args.manifest_sha256, args.owner_provenance, decision,
                      decision_kind)
            result = run.execute(args.max_dispatch)
    except (ContractError, OSError, ValueError, KeyError, TypeError) as error:
        if not isinstance(error, ContractError):
            error = ContractError("malformed_input", f"{type(error).__name__}: {error}")
        print(f"REFUSE {error}", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(pc.render(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
