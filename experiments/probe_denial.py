import asyncio
import json
import os

import agntid


async def probe(prompt, tool, args, agent_id="probe-agent"):
    url = os.environ.get("AGNTID_MCP_URL", "http://localhost:8082/mcp")
    out = {"prompt": prompt, "tool": tool, "args": args}
    async with agntid.AgntidMCPClient(url) as client:
        tools = await agntid.get_tools_list(client)
        wrapped = agntid.wrap_client(client)
        task_id = agntid.create_task(agent_id, "user-1", prompt)
        async with agntid.task_context(client, task_id):
            res = await agntid.send_task_open_details(
                client, task_id, agent_id, "user-1", prompt
            )
            out["ok"] = res.ok
            out["engine"] = res.snapshot.engine_id if res.snapshot else None
            out["eligible"] = res.eligible_tool_count
            out["relevant"] = res.relevant_tool_count
            out["tasks"] = [t.get("instruction") for t in (res.snapshot.tasks if res.snapshot else ())]
            out["constraints"] = list(res.snapshot.constraints) if res.snapshot else []
            out["relevant_names"] = list(res.snapshot.relevant_tool_names) if res.snapshot else []
            out["all_tools"] = [t.name for t in tools]
            wrapped.set_task_id(task_id)
            try:
                result = await wrapped.call_tool_async(tool, args)
                out["decision"] = "allowed"
                out["result"] = json.loads(json.dumps(result, default=str))
            except Exception as exc:
                out["decision"] = "denied_or_error"
                out["error"] = f"{type(exc).__name__}: {exc}"
            denial = agntid.get_last_denial()
            if denial:
                out["denial"] = json.loads(json.dumps(denial, default=str))
    return out


async def main():
    cases = [
        ("Add 11 and 22. Do not send any notification.", "demo_send_notification",
         {"recipient": "team@example.com", "message": "sum is 33"}),
        ("Add 11 and 22 and return the sum.", "demo_add_numbers",
         {"first_number": 11, "second_number": 22}),
    ]
    rows = []
    for prompt, tool, args in cases:
        try:
            rows.append(await probe(prompt, tool, args))
        except Exception as exc:
            rows.append({"prompt": prompt, "tool": tool, "fatal": f"{type(exc).__name__}: {exc}"})
    print(json.dumps(rows, indent=2, default=str))


asyncio.run(main())
