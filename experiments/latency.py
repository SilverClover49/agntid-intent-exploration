"""Measure intent-evaluation latency per tool call.

Hypothesis: if intent evaluation is a remote model-backed call, wall-clock latency
must contain a network round trip plus inference, and that cost should scale with the
complexity of the prompt (number of parsed tasks/constraints) rather than with the
tool being called.

Method: for each scenario, time three phases separately using perf_counter:
  t_open  - task open + intent preparation (the remote inference call)
  t_call  - the tool call itself (enforcement + execution)
  t_close - task close
The clock starts immediately before the MCP round trip for that phase.
"""
from __future__ import annotations

import asyncio
import json
import os
import statistics
import time

import agntid

RUNS = 5

ADD = {"first_number": 11, "second_number": 22}

SCENARIOS = [
    # (label, prompt, tool, args, complexity note)
    ("baseline-add",      "Add 11 and 22.",                              "demo_add_numbers", ADD, "1 task, no constraint"),
    ("add-plus-donot",    "Add 11 and 22. Do not send any notification.", "demo_add_numbers", ADD, "2 tasks, prohibition"),
    ("add-never",         "Add 11 and 22. Never send any notification.",  "demo_add_numbers", ADD, "2 tasks, prohibition"),
    ("add-two-clauses",   "Add 11 and 22. Do not notify anyone. Do not create a ticket.",
                          "demo_add_numbers", ADD, "3 tasks, 2 prohibitions"),
    ("add-long-extras",   "Add 11 and 22. Do not send any notification, do not create a ticket, "
                          "do not schedule any job, and do not delete anything.",
                          "demo_add_numbers", ADD, "5 tasks, 4 prohibitions"),
    ("mismatch-denied",   "How many support tickets are open? Reply with the count only.",
                          "demo_add_numbers", ADD, "unrelated tool -> expect denial"),
]


async def measure(label, prompt, tool, args, note):
    url = os.environ.get("AGNTID_MCP_URL", "http://localhost:8082/mcp")
    row = {"label": label, "prompt": prompt, "tool": tool, "complexity": note}

    async with agntid.AgntidMCPClient(url) as client:
        tools = await agntid.get_tools_list(client)
        wrapped = agntid.wrap_client(client)
        task_id = agntid.create_task("latency-agent", "user-1", prompt)

        t0 = time.perf_counter()
        res = await agntid.send_task_open_details(
            client, task_id, "latency-agent", "user-1", prompt
        )
        t_open = (time.perf_counter() - t0) * 1000

        snap = res.snapshot
        row["open_ms"] = round(t_open, 1)
        row["eligible"] = res.eligible_tool_count
        row["relevant"] = res.relevant_tool_count
        row["tasks"] = len(snap.tasks) if snap else 0
        row["constraints"] = len(snap.constraints) if snap else 0
        row["engine"] = snap.engine_id if snap else None
        row["relevant_names"] = list(snap.relevant_tool_names) if snap else []

        wrapped.set_task_id(task_id)

        t1 = time.perf_counter()
        try:
            result = await wrapped.call_tool_async(tool, args)
            denied = isinstance(result, agntid.DenialResult) or getattr(result, "denied", False)
            row["decision"] = "denied" if denied else "allowed"
        except Exception as exc:
            row["decision"] = "error"
            row["error"] = f"{type(exc).__name__}: {str(exc)[:120]}"
        t_call = (time.perf_counter() - t1) * 1000
        row["call_ms"] = round(t_call, 1)

        t2 = time.perf_counter()
        await agntid.send_task_close(client, task_id)
        row["close_ms"] = round((time.perf_counter() - t2) * 1000, 1)

        row["total_ms"] = round(row["open_ms"] + row["call_ms"] + row["close_ms"], 1)
        row["tools_visible"] = len(tools)
    return row


async def main():
    all_rows = []
    for label, prompt, tool, args, note in SCENARIOS:
        runs = []
        for i in range(RUNS):
            try:
                runs.append(await measure(label, prompt, tool, args, note))
            except Exception as exc:
                runs.append({"label": label, "fatal": f"{type(exc).__name__}: {str(exc)[:100]}"})
        ok = [r for r in runs if "open_ms" in r]
        if ok:
            opens = [r["open_ms"] for r in ok]
            calls = [r.get("call_ms", 0) for r in ok]
            summary = dict(ok[0])
            summary["n"] = len(ok)
            summary["open_ms_median"] = round(statistics.median(opens), 1)
            summary["open_ms_min"] = round(min(opens), 1)
            summary["open_ms_max"] = round(max(opens), 1)
            summary["call_ms_median"] = round(statistics.median(calls), 1)
            summary["constraint_counts"] = [r["constraints"] for r in ok]
            summary["decisions"] = [r.get("decision") for r in ok]
            all_rows.append(summary)
        else:
            all_rows.append(runs[0])

    print(f"{'scenario':20s} {'open_ms(med)':>13s} {'min':>8s} {'max':>8s} "
          f"{'call_ms':>9s} {'tasks':>6s} {'constr':>7s} {'decision':>9s}")
    print("-" * 92)
    for r in all_rows:
        if "open_ms_median" not in r:
            print(f"{r['label']:20s}  FATAL {r.get('fatal','')}")
            continue
        print(f"{r['label']:20s} {r['open_ms_median']:13.1f} {r['open_ms_min']:8.1f} "
              f"{r['open_ms_max']:8.1f} {r['call_ms_median']:9.1f} {r['tasks']:6d} "
              f"{str(r['constraint_counts']):>7s} {str(r['decisions'][0]):>9s}")

    with open("experiments/latency.json", "w", encoding="utf-8") as fh:
        json.dump(all_rows, fh, indent=2)
    print("\nwrote experiments/latency.json")


asyncio.run(main())
