"""Dump the exact object AgntID's runtime returns, with no interpretation."""
import asyncio
import json
import os

import agntid

PROMPT = "Add 11 and 22. Do not send any notification."


async def main():
    url = os.environ.get("AGNTID_MCP_URL", "http://localhost:8082/mcp")
    async with agntid.AgntidMCPClient(url) as client:
        await agntid.get_tools_list(client)
        task_id = agntid.create_task("dump-agent", "user-1", PROMPT)
        result = await agntid.send_task_open(
            client, task_id, "dump-agent", "user-1", PROMPT
        )

        print("TYPE:", type(result))
        print("ATTRS:", [a for a in dir(result) if not a.startswith("_")])
        print()

        for attr in ("structured_content", "structuredContent", "content", "meta", "isError"):
            v = getattr(result, attr, "<absent>")
            if v == "<absent>":
                continue
            print(f"--- {attr} ---")
            print(f"type={type(v)}")
            try:
                print(json.dumps(v, indent=2, default=str)[:3000])
            except Exception:
                print(str(v)[:3000])
            print()

        print("--- FULL repr ---")
        print(json.dumps(str(result), indent=2)[:2000])

        await agntid.send_task_close(client, task_id)


asyncio.run(main())
