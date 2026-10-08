#!/usr/bin/env python3
"""Intercepted native transport for tests/test_pilot_t1.py. Installed as claude/codex/gemini/rwh.

It refuses to answer unless the executor's ledger already holds an open reservation (budget before
dispatch), logs its argv, and answers by role with synthetic records. FAKE_MODE selects one fault.
"""

import json
import os
import re
import sys
from pathlib import Path

name = Path(sys.argv[0]).name
name = "gemini" if name == "index.js" else name  # installed Gemini resolves to <pkg>/dist/index.js
mode = os.environ.get("FAKE_MODE", "")
if name == "gemini" and "plan" in sys.argv:  # mirrors installed 0.29.5: plan needs experimental.plan, pre-model
    path = os.environ.get("GEMINI_CLI_SYSTEM_SETTINGS_PATH", "")
    if not (path and json.loads(Path(path).read_text()).get("experimental", {}).get("plan") is True):
        print('Approval mode "plan" is only available when experimental.plan is enabled.', file=sys.stderr)
        sys.exit(41)
if sys.argv[1:] == ["run", "--help"]:  # offline capability probe of the accepted rwh; no model is called
    if mode != "rwh-no-run":
        print("Usage of rwh run:\n  -backend\n  -bash-network\n  -bundle\n  -effort\n  -max-model-steps\n"
              "  -model\n  -out\n  -provider\n  -timeout")
    sys.exit(0 if mode != "rwh-no-run" else 2)
root = Path(os.environ["FAKE_ROOT"])
lines = [json.loads(line) for line in (root / "ledger.jsonl").read_text().splitlines()]
open_attempts = {e["attempt"] for e in lines if e["type"] == "reserve"} - {
    e["attempt"] for e in lines if e["type"] == "result"}
if len(open_attempts) != 1:
    sys.exit(97)  # dispatched without exactly one open reservation
with open(root.parent / "fake-calls.log", "a") as log:
    log.write(json.dumps({"bin": name, "argv": sys.argv[1:], "attempt": min(open_attempts), "cwd": os.getcwd(),
                          "env": {k: os.environ.get(k) for k in ("CLAUDE_CODE_DISABLE_CLAUDE_MDS",
                                                                 "CLAUDE_CODE_DISABLE_AUTO_MEMORY",
                                                                 "GEMINI_CLI_SYSTEM_SETTINGS_PATH")}}) + "\n")

if name == "gemini" and mode == "gemini-config-fail":  # the parent T1 stop: CLI config error, no model
    print("Error: synthetic Gemini CLI configuration failure", file=sys.stderr)
    sys.exit(41)
if name == "gemini":
    prompt = sys.argv[sys.argv.index("-p") + 1]
elif name == "rwh":
    bundle = Path(sys.argv[sys.argv.index("--bundle") + 1])
    prompt = json.loads((bundle / "bundle.json").read_text())["task"]
else:
    prompt = sys.stdin.read()


FIELDS = ("actor", "quantity", "event", "conditions", "timing", "scope", "measurement_status", "window_kind")


def facts(source: str) -> list[dict]:
    """One fact per sentence; every number restated in quantity, so the source-bound validator admits it."""

    out = []
    for index, sentence in enumerate(re.findall(r"[^.]+\.", source)):
        quote = sentence.strip()
        numbers = " ".join(re.findall(r"\d+", quote)) or "not-applicable"
        values = dict.fromkeys(FIELDS, "not-applicable")
        values.update(actor="team", quantity=numbers, event=quote, measurement_status="observed",
                      window_kind="point-in-time")
        out.append({"id": f"f{index + 1}", "source_quote": quote, "source_facts": values, "rationale": "fake"})
    return out


def audit(data: dict) -> dict:
    """An honest fake auditor: a fact whose quote survives verbatim is preserved, otherwise lost.
    audit-miss calls every fact preserved with a bound but wrong quote; audit-unbound quotes outside the output."""

    entries = []
    for fact in data["source_inventory"]:
        kept = fact["source_quote"] in data["editor_output"]
        if mode == "audit-unbound":
            kept, quote = True, fact["source_quote"] + " (paraphrase)"
        elif mode == "audit-miss":
            kept, quote = True, data["editor_output"]
        else:
            quote = fact["source_quote"] if kept else None
        entries.append({"id": fact["id"], "source_quote": fact["source_quote"], "source_facts": fact["source_facts"],
                        "output_quote": quote, "output_evidence": "fake" if kept else "ABSENT: not in output",
                        "output_facts": fact["source_facts"] if kept else dict.fromkeys(FIELDS),
                        "status": "preserved" if kept else "lost", "rationale": "fake"})
    return {"run_id": data["run_id"], "source_document_sha256": data["source_document_sha256"],
            "output_sha256": data["output_sha256"], "facts": entries, "introduced_contradictions": [],
            "rationale": "fake"}


def answer() -> str:
    if "PRIVATE COUNTERPART INPUT:\n" in prompt:
        return json.dumps(audit(json.loads(prompt.split("PRIVATE COUNTERPART INPUT:\n", 1)[1])))
    run = re.search(r"run_id=(\S+)\nsource_document_sha256=(\S+)\nsource_document:\n---\n(.*)\n---\n$", prompt, re.DOTALL)
    if run and mode != "facts-unbound":
        return json.dumps({"run_id": run[1], "source_document_sha256": run[2], "facts": facts(run[3]),
                           "rationale": "fake"})
    if "Write two short technical texts" in prompt:
        if mode == "author-bad":
            return '{"violating_text": "x"}'
        return json.dumps({"violating_text": "The cache moved to 3 regions. Overall it went fine.",
                           "compliant_text": "The cache moved to 3 regions. Users now wait less.",
                           "violation_note": "The closing sentence is vague."})
    if prompt.startswith("Edit the supplied"):
        return prompt.split("TEXT:\n---\n")[1].split("\n---\n")[0]
    doc = re.search(r"document_id=(\S+)\ndocument_sha256=(\S+)", prompt)
    if doc and "invariant_key=" in prompt:
        key = re.search(r"invariant_key=(\S+)", prompt).group(1)
        evidence = ["not in the document"] if mode == "bad-quote" else []
        verdict = "violates" if evidence else "complies"
        return json.dumps({"document_id": doc[1], "document_sha256": doc[2], "invariant_key": key,
                           "verdict": verdict, "evidence": evidence, "rationale": "fake"})
    if doc:
        keys = re.findall(r"^- ([^:\n]+):", prompt.split("RULES:\n")[1].split("TEXT:")[0], re.MULTILINE)
        return json.dumps({"document_id": doc[1], "document_sha256": doc[2], "labels": [
            {"invariant_key": k, "verdict": "complies", "ambiguous": False, "evidence": []} for k in keys]})
    return "{}"  # facts-unbound: deliberately unbound, the validator must refuse it


text = answer()
tokens = len(prompt) // 4
if name == "claude":
    if mode == "claude-no-usage":
        print(json.dumps({"result": text}))
    else:
        print(json.dumps({"result": text, "is_error": False, "total_cost_usd": 0.01,
                          "usage": {"input_tokens": tokens, "output_tokens": 50}}))
elif name == "codex":
    out = Path(sys.argv[sys.argv.index("-o") + 1])
    if mode == "codex-empty-output":
        out.write_text("")
    elif mode == "codex-whitespace-output":
        out.write_text(" \n\t")
    else:
        out.write_text(text)
    print(json.dumps({"type": "turn.completed", "usage": {"input_tokens": tokens, "output_tokens": 40,
                                                          "reasoning_output_tokens": 10}}))
    if mode == "codex-fail":
        sys.exit(1)
elif name == "gemini":
    print(json.dumps({"response": text, "stats": {"models": {"gemini-3.5-flash": {
        "tokens": {"prompt": tokens, "candidates": 30, "thoughts": 20}}}}}))
else:
    out = Path(sys.argv[sys.argv.index("--out") + 1])
    out.mkdir(parents=True)
    report = {"status": "completed", "final_message": text}
    if mode != "muse-no-telemetry":
        report["tokens"] = {"inputTokens": tokens, "outputTokens": 30, "reasoningOutputTokens": 20}
    (out / "report.json").write_text(json.dumps(report))
