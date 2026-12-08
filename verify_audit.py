"""Independent verification: find what AgntID's runtime stored for a task id.

Reads the runtime's own SQLite audit database (copied out of the container).
This process never talks to the SDK, so whatever it prints did not come from
the agent that sent the prompt.
"""
import json
import sqlite3
import sys

task_id = sys.argv[1]
db = sqlite3.connect("audit_copy.db")
db.row_factory = sqlite3.Row
cur = db.cursor()

rows = cur.execute(
    "SELECT id, timestamp, event_type, result, message, data FROM audit_events "
    "WHERE (data LIKE ? OR data LIKE ?) ORDER BY rowid ASC",
    (f"%{task_id}%", f"%{task_id[:8]}%"),
).fetchall()

print("=" * 74)
print("  AGNTiD RUNTIME AUDIT TRAIL  (their storage, not the agent)")
print("=" * 74)
print(f"  rows found for task_id {task_id}: {len(rows)}")
print()

for r in rows:
    raw = r["data"]
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode("utf-8", "replace")
    try:
        obj = json.loads(raw)
    except Exception:
        print(f"  {r['timestamp']}  {r['message']}")
        continue

    d = obj.get("details", {})
    print(f"  event     : {r['event_type']}  result={r['result']}")
    print(f"  timestamp : {r['timestamp']}")
    print(f"  message   : {r['message']}")
    if d.get("prompt") is not None:
        print(f"  PROMPT STORED BY AGNTID : {d['prompt']!r}")
    if d.get("task_id"):
        print(f"  task_id   : {d['task_id']}")
    if d.get("agent_id"):
        print(f"  agent_id  : {d['agent_id']}")
    print()

print("=" * 74)
print("  If the prompt above matches what the terminal sent, the terminal")
print("  did not invent it: AgntID's own database recorded the same string.")
print("=" * 74)
