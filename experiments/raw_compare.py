"""Send an identical prompt N times; compare the RAW intent snapshot each time.

Reads structured_content['result']['intent']['snapshot'] directly from the
runtime response. For each run it records the per-task instruction, polarity and
nested constraints, then reports which runs differ from the first.
"""
import asyncio
import hashlib
import json
import os
import sys

import agntid

PROMPT = os.environ.get("DEMO_PROMPT", "Add 11 and 22. Do not send any notification.")
RUNS = int(sys.argv[1]) if len(sys.argv) > 1 else 5


def extract(result):
    sc = getattr(result, "structured_content", None) or {}
    inner = sc.get("result", sc)
    return inner.get("intent", {}).get("snapshot") or {}


def summarise(snap):
    tasks = []
    for t in snap.get("tasks", []):
        tasks.append({
            "instruction": t.get("instruction"),
            "polarity": t.get("polarity"),
            "verb": t.get("verb"),
            "constraints": t.get("constraints"),
        })
    return {
        "engine": snap.get("engine_id"),
        "version": snap.get("engine_version"),
        "tasks": tasks,
        "top_constraints": snap.get("constraints"),
        "tool_scores": [(a.get("tool_id"), a.get("score")) for a in snap.get("tool_assessments", [])],
    }


async def main():
    url = os.environ.get("AGNTID_MCP_URL", "http://localhost:8082/mcp")
    print("=" * 78)
    print(f"  SAME PROMPT x{RUNS} - RAW SNAPSHOT COMPARISON")
    print("=" * 78)
    print(f"  {PROMPT!r}")
    print()

    records = []
    async with agntid.AgntidMCPClient(url) as client:
        await agntid.get_tools_list(client)
        for i in range(1, RUNS + 1):
            aid = f"raw-{i}"
            tid = agntid.create_task(aid, "user-1", PROMPT)
            res = await agntid.send_task_open(client, tid, aid, "user-1", PROMPT)
            snap = extract(res)
            s = summarise(snap)
            h = hashlib.sha256(json.dumps(s, sort_keys=True).encode()).hexdigest()[:12]
            records.append((i, tid, s, h))

            print(f"  run {i}  task_id={tid}")
            print(f"         engine={s['engine']}/{s['version']}   fingerprint={h}")
            for t in s["tasks"]:
                print(f"           [{t['polarity']:10s}] {t['instruction']!r}")
                print(f"                        constraints={t['constraints']}")
            print(f"         tool scores: {s['tool_scores']}")
            print()
            await agntid.send_task_close(client, tid)

    print("=" * 78)
    print("  FINGERPRINTS")
    for i, tid, s, h in records:
        print(f"    run {i}: {h}")
    uniq = {h for _, _, _, h in records}
    print()
    if len(uniq) == 1:
        print(f"  All {RUNS} runs produced an IDENTICAL snapshot.")
    else:
        print(f"  *** {len(uniq)} DISTINCT snapshots from {RUNS} identical requests ***")
        base = records[0][3]
        for i, tid, s, h in records:
            if h != base:
                print(f"\n  run {i} differs from run 1:")
                print("   ", json.dumps(s, indent=2)[:900])
    print("=" * 78)


asyncio.run(main())
