"""AgntID intent demo - fully self-contained and repeatable.

Shows, in order:
  1. the exact prompt, before anything is sent
  2. N identical sends, capturing the RAW snapshot AgntID returns
  3. what stayed stable and what moved
  4. the summarised `constraints` field that SDK integrators actually read
  5. task ids for independent verification against the runtime's audit db

Nothing here reformats AgntID's data. Section 2 reads structured_content verbatim.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone

import agntid

PROMPT = os.environ.get("DEMO_PROMPT", "Add 11 and 22. Do not send any notification.")
RUNS = int(sys.argv[1]) if len(sys.argv) > 1 else 5
OUT_IDS = os.path.join(os.path.dirname(__file__), "..", "..", "task_ids.txt")


def rule(ch="=", n=78):
    print(ch * n)


def head(title):
    print()
    rule()
    print(f"  {title}")
    rule()
    print()


def snapshot_of(result):
    sc = getattr(result, "structured_content", None) or {}
    inner = sc.get("result", sc)
    return (inner.get("intent") or {}).get("snapshot") or {}


def fingerprint(snap):
    keep = {
        "engine": snap.get("engine_id"),
        "version": snap.get("engine_version"),
        "tasks": [
            {
                "instruction": t.get("instruction"),
                "polarity": t.get("polarity"),
                "constraints": t.get("constraints"),
            }
            for t in snap.get("tasks", [])
        ],
        "top": snap.get("constraints"),
        "scores": [(a.get("tool_id"), a.get("score")) for a in snap.get("tool_assessments", [])],
    }
    return hashlib.sha256(json.dumps(keep, sort_keys=True).encode()).hexdigest()[:12], keep


async def main():
    url = os.environ.get("AGNTID_MCP_URL", "http://localhost:8082/mcp")

    # ---------- 1 ----------
    head("1.  PROMPT TO BE SENT  (shown before sending)")
    print(f"  {PROMPT!r}")
    print()
    print("  This exact string is sent on every run below. Never edited.")
    print(f"  Runtime   : {url}")
    print(f"  Clock     : {datetime.now(timezone.utc).isoformat()}")
    print(f"  Repeats   : {RUNS}")

    runs = []
    async with agntid.AgntidMCPClient(url) as client:
        await agntid.get_tools_list(client)

        # ---------- 2 ----------
        head("2.  RAW SNAPSHOT RETURNED BY AGNTID, PER RUN")
        for i in range(1, RUNS + 1):
            aid = f"demo-agent-r{i}"
            tid = agntid.create_task(aid, "user-1", PROMPT)
            t0 = time.perf_counter()
            res = await agntid.send_task_open(client, tid, aid, "user-1", PROMPT)
            ms = (time.perf_counter() - t0) * 1000
            snap = snapshot_of(res)
            fp, keep = fingerprint(snap)

            print(f"  run {i}   task_id {tid}   ({ms:.0f} ms)")
            print(f"          engine {keep['engine']}/{keep['version']}   fingerprint {fp}")

            for t in snap.get("tasks", []):
                print(f"          [{t.get('polarity','?'):10s}] {t.get('instruction')!r}")
                print(f"                       nested constraints: {t.get('constraints')}")

            tc = snap.get("constraints")
            tag = "NULL" if tc is None else json.dumps(tc)
            print(f"          top-level `constraints` field: {tag}")
            print()

            runs.append({
                "i": i, "task_id": tid, "fp": fp, "snap": snap,
                "polarity": [t.get("polarity") for t in snap.get("tasks", [])],
                "prohibited": [
                    tuple(t.get("constraints") or [])
                    for t in snap.get("tasks", []) if t.get("polarity") == "prohibited"
                ],
                "required": [
                    tuple(t.get("constraints") or [])
                    for t in snap.get("tasks", []) if t.get("polarity") == "required"
                ],
                "top": tc,
                "scores": [(a.get("tool_id"), a.get("score")) for a in snap.get("tool_assessments", [])],
            })

            await agntid.send_task_close(client, tid)

    # ---------- 3 ----------
    head("3.  WHAT STAYED STABLE, WHAT MOVED")

    def stability(name, values):
        uniq = {json.dumps(v, sort_keys=True) for v in values}
        ok = len(uniq) == 1
        mark = "STABLE" if ok else f"VARIES ({len(uniq)} versions)"
        print(f"  {name:34s} {mark}")
        if not ok:
            for v in sorted(uniq):
                print(f"       {v}")
        return ok

    stability("task polarity (required/prohibited)", [r["polarity"] for r in runs])
    stability("PROHIBITION constraint text", [r["prohibited"] for r in runs])
    stability("required-task constraint wording", [r["required"] for r in runs])
    stability("tool_assessments scores", [r["scores"] for r in runs])
    print()
    stability("top-level `constraints` field", [r["top"] for r in runs])

    # ---------- 4 ----------
    head("4.  THE FIELD INTEGRATORS ACTUALLY READ")

    nulls = sum(1 for r in runs if r["top"] is None)
    filled = [r for r in runs if r["top"] is not None]

    carries_prohibition = 0
    carries_instruction = 0
    for r in filled:
        blob = " ".join(str(x) for x in (r["top"] or [])).lower()
        if "not " in blob or "do not" in blob or "never" in blob:
            carries_prohibition += 1
        else:
            carries_instruction += 1

    print(f"  The SDK maps `TaskIntentSnapshot.constraints` to this top-level field.")
    print()
    print(f"  runs where it was NULL            : {nulls} / {len(runs)}")
    print(f"  runs where it held the PROHIBITION: {carries_prohibition} / {len(runs)}")
    print(f"  runs where it held the INSTRUCTION: {carries_instruction} / {len(runs)}")
    print()
    for r in filled:
        print(f"  run {r['i']}: {json.dumps(r['top'])}")
    print()

    if nulls and filled:
        print("  So the aggregate is absent most of the time. When it does appear,")
        print("  it can carry the instruction rather than the prohibition —")
        print("  the opposite of what a consumer of this field needs.")
    elif nulls == len(runs):
        print("  The aggregate was empty on every run, even though the prohibition")
        print("  was correctly captured per task. Integrators reading this field get")
        print("  nothing, with no indication the per-task analysis succeeded.")
    else:
        print("  The aggregate varied between runs on identical input.")

    # ---------- 5 ----------
    head("5.  TASK IDS  (verify these against the runtime's own audit db)")
    for r in runs:
        print(f"  {r['task_id']}")
    try:
        with open(OUT_IDS, "w", encoding="utf-8") as fh:
            fh.write("\n".join(r["task_id"] for r in runs))
        print(f"\n  saved to task_ids.txt")
    except Exception as exc:
        print(f"\n  (could not save task_ids.txt: {exc})")

    print()
    rule()
    print("  Next: run 2_verify_audit.bat and paste one of the task ids above.")
    print("  That reads AgntID's own audit database, not this script.")
    rule()


asyncio.run(main())
