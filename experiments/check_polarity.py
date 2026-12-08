"""What does the per-task analysis actually return, run to run?"""
import asyncio
import json
import os

import agntid

PROMPT = "Add 11 and 22. Do not send any notification."


async def main():
    url = os.environ.get("AGNTID_MCP_URL", "http://localhost:8082/mcp")
    async with agntid.AgntidMCPClient(url) as client:
        await agntid.get_tools_list(client)
        for i in range(1, 7):
            aid = f"p{i}"
            tid = agntid.create_task(aid, "user-1", PROMPT)
            res = await agntid.send_task_open(client, tid, aid, "user-1", PROMPT)
            sc = getattr(res, "structured_content", None) or {}
            snap = (sc.get("result", sc).get("intent") or {}).get("snapshot") or {}
            tasks = snap.get("tasks") or []
            print(f"run {i}: {len(tasks)} task(s)")
            for t in tasks:
                print(f"   polarity={t.get('polarity')!r:14s} "
                      f"instruction={t.get('instruction')!r}")
                print(f"   nested constraints={t.get('constraints')}")
            if not tasks:
                print("   NO TASKS RETURNED")
            print()
            await agntid.send_task_close(client, tid)


asyncio.run(main())
