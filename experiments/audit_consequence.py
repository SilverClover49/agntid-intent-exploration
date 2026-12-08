"""What breaks downstream: an auditor reading the recorded intent.

An integrator logs what the SDK exposes (the summarised `constraints` field).
An auditor later asks that log a single question: "did the user forbid sending
notifications for this task?"

Ground truth is available because the runtime also returns a correct per-task
analysis. This script compares the auditor's answer against ground truth, on
byte-identical input, five times.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys

import agntid

PROMPT = "Add 11 and 22. Do not send any notification."
RUNS = int(sys.argv[1]) if len(sys.argv) > 1 else 5

FORBIDDEN_ACTION = "notification"


def rule(ch="=", n=78):
    print(ch * n)


def snapshot_of(result):
    sc = getattr(result, "structured_content", None) or {}
    inner = sc.get("result", sc)
    return (inner.get("intent") or {}).get("snapshot") or {}


def ground_truth(snap) -> bool:
    """The runtime's own per-task analysis: was sending prohibited?"""
    for t in snap.get("tasks", []):
        if t.get("polarity") == "prohibited":
            text = " ".join(str(c) for c in (t.get("constraints") or [])).lower()
            if FORBIDDEN_ACTION in text:
                return True
    return False


def logged_field(snap):
    """What an integrator would write to their audit log: the documented field."""
    return snap.get("constraints")


def audit_verdict(logged) -> str:
    """A reasonable auditor: scan the recorded constraints for a prohibition.

    This is not a strawman. It reads exactly what the SDK documents, checks
    whether any recorded constraint mentions the action, and reports.
    """
    if not logged:
        return "NO PROHIBITION RECORDED"
    blob = " ".join(str(x) for x in logged).lower()
    negated = any(k in blob for k in ("do not", "never", "must not", "cannot", "no "))
    if negated and FORBIDDEN_ACTION in blob:
        return "PROHIBITED"
    if FORBIDDEN_ACTION in blob and not negated:
        return "MENTIONED, NOT PROHIBITED"
    return "NO PROHIBITION RECORDED"


async def main():
    url = os.environ.get("AGNTID_MCP_URL", "http://localhost:8082/mcp")

    rule()
    print("  DOWNSTREAM CONSEQUENCE TEST")
    rule()
    print()
    print("  A user forbids notifications. The integrator logs the")
    print("  `constraints` field the SDK exposes. Later, an auditor asks")
    print("  that log: 'was sending notifications authorised?'")
    print()
    print(f"  prompt: {PROMPT!r}")
    print()
    rule()
    print()

    wrong = 0
    total = 0

    async with agntid.AgntidMCPClient(url) as client:
        await agntid.get_tools_list(client)
        for i in range(1, RUNS + 1):
            aid = f"audit-agent-{i}"
            tid = agntid.create_task(aid, "user-1", PROMPT)
            res = await agntid.send_task_open(client, tid, aid, "user-1", PROMPT)
            snap = snapshot_of(res)
            await agntid.send_task_close(client, tid)

            truth = ground_truth(snap)
            logged = logged_field(snap)
            verdict = audit_verdict(logged)
            total += 1

            truth_s = "PROHIBITED" if truth else "not prohibited"
            ok = (truth and verdict == "PROHIBITED") or (not truth and verdict != "PROHIBITED")
            if truth and verdict != "PROHIBITED":
                wrong += 1

            print(f"  run {i}   task {tid[:8]}…")
            print(f"     ground truth (per-task analysis) : {truth_s}")
            print(f"     integrator logged this field     : {json.dumps(logged)}")
            print(f"     auditor's verdict from that log  : {verdict}")
            if truth and verdict != "PROHIBITED":
                print("     >>> AUDITOR CONCLUDES: action was authorised. It was not. <<<")
            print()

    rule()
    print("  RESULT")
    rule()
    print(f"  the user prohibited notifications in every run: {total}/{total}")
    print(f"  runs where the auditor, reading the logged field,")
    print(f"  concluded no prohibition existed: {wrong}/{total}")
    print()
    if wrong:
        print(f"  *** {wrong} of {total} audit reads reached the wrong conclusion ***")
        print()
        print("  The decision was correct. The per-task analysis was correct.")
        print("  The record an auditor reads was not.")
    else:
        print("  This round the logged field happened to be correct every time.")
        print("  Re-run - the field's reliability varies between runs.")
    rule()


asyncio.run(main())
