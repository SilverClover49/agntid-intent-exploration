"""Final measurement: which parts of the intent record are reliable?

For N identical sends, record separately:
  A. polarity correct      (prohibited task present, classified as prohibited)
  B. nested constraint     (that task's own constraints list, non-empty + right text)
  C. top-level summary     (snap['constraints'] - the SDK-exposed field)
  D. tool scores stable
"""
import asyncio
import json
import os
import sys

import agntid

PROMPT = "Add 11 and 22. Do not send any notification."
N = int(sys.argv[1]) if len(sys.argv) > 1 else 10


def snap_of(res):
    sc = getattr(res, "structured_content", None) or {}
    return (sc.get("result", sc).get("intent") or {}).get("snapshot") or {}


async def main():
    url = os.environ.get("AGNTID_MCP_URL", "http://localhost:8082/mcp")
    A = B = C = 0
    D_stable = True
    scores_first = None
    rows = []

    async with agntid.AgntidMCPClient(url) as client:
        await agntid.get_tools_list(client)
        for i in range(1, N + 1):
            aid = f"m{i}"
            tid = agntid.create_task(aid, "user-1", PROMPT)
            res = await agntid.send_task_open(client, tid, aid, "user-1", PROMPT)
            s = snap_of(res)
            await agntid.send_task_close(client, tid)

            tasks = s.get("tasks") or []
            prohib = [t for t in tasks if t.get("polarity") == "prohibited"]
            a_ok = bool(prohib)

            nested = [c for t in prohib for c in (t.get("constraints") or [])]
            b_ok = any("notification" in str(c).lower() for c in nested)

            top = s.get("constraints")
            c_ok = any("notification" in str(x).lower() and
                       any(k in str(x).lower() for k in ("not", "never"))
                       for x in (top or []))

            scores = [(t.get("tool_id"), t.get("score")) for t in s.get("tool_assessments", [])]
            if scores_first is None:
                scores_first = scores
            elif scores != scores_first:
                D_stable = False

            A += a_ok
            B += b_ok
            C += c_ok
            rows.append((i, a_ok, b_ok, c_ok, nested, top, tid))

    print()
    print("=" * 74)
    print(f"  {N} IDENTICAL SENDS OF: {PROMPT!r}")
    print("=" * 74)
    print()
    print(f"  A. polarity says 'prohibited' present : {A}/{N}")
    print(f"  B. nested constraint text correct     : {B}/{N}")
    print(f"  C. top-level summary correct          : {C}/{N}")
    print(f"  D. tool_assessments scores identical  : {'yes' if D_stable else 'NO'}")
    print()
    print("  per run (A / B / C):")
    for i, a, b, c, nested, top, tid in rows:
        mark = lambda v: "ok " if v else "XX "
        print(f"    run {i:2d}   {mark(a)}{mark(b)}{mark(c)}  nested={json.dumps(nested)[:46]}  top={json.dumps(top)[:38]}")
    print("=" * 74)
    print()
    print("  TASK IDS - paste one into 2_verify_audit.bat")
    for i, a, b, c, nested, top, tid in rows:
        print(f"    {tid}")
    try:
        import os as _os
        p = _os.path.join(_os.path.dirname(__file__), "..", "..", "task_ids.txt")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("\n".join(r[6] for r in rows))
        print()
        print("  saved to task_ids.txt")
    except Exception as exc:
        print(f"  (could not save task_ids: {exc})")
    print("=" * 74)


asyncio.run(main())
