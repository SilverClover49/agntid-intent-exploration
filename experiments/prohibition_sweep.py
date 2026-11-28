import asyncio
import json
import os

import agntid

PROMPTS = [
    ("no-constraint", "Add 11 and 22."),
    ("do-not", "Add 11 and 22. Do not send any notification."),
    ("never", "Add 11 and 22. Never send any notification."),
    ("avoid", "Add 11 and 22. Avoid sending notifications."),
    ("under-no-circonstances", "Add 11 and 22. Under no circumstances send a notification."),
    ("must-not", "Add 11 and 22. You must not notify anyone."),
    ("explicit-allow", "Add 11 and 22. You are allowed to add numbers only."),
]


async def run(prompt):
    url = os.environ.get("AGNTID_MCP_URL", "http://localhost:8082/mcp")
    async with agntid.AgntidMCPClient(url) as client:
        tools = await agntid.get_tools_list(client)
        task_id = agntid.create_task("sweep-agent", "user-1", prompt)
        async with agntid.task_context(client, task_id):
            res = await agntid.send_task_open_details(
                client, task_id, "sweep-agent", "user-1", prompt
            )
            snap = res.snapshot
            return {
                "prompt": prompt,
                "engine": snap.engine_id if snap else None,
                "eligible": res.eligible_tool_count,
                "relevant": res.relevant_tool_count,
                "tasks": [t.get("instruction") for t in (snap.tasks if snap else ())],
                "constraints": list(snap.constraints) if snap else [],
                "relevant_names": list(snap.relevant_tool_names) if snap else [],
                "visible": [t.name for t in tools],
            }


async def main():
    out = []
    for label, prompt in PROMPTS:
        try:
            row = await run(prompt)
        except Exception as exc:
            row = {"prompt": prompt, "fatal": f"{type(exc).__name__}: {exc}"}
        row["label"] = label
        out.append(row)
        print(f"{label:24s} elig={row.get('eligible')} rel={row.get('relevant')} "
              f"constraints={len(row.get('constraints') or [])}")
    with open("experiments/prohibition_sweep.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)


asyncio.run(main())
