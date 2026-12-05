# Preflight — run 30 minutes before your Dec 8 slot

Do these in order. Do not improvise on stage.

## 1. Docker running (2 min)

```powershell
Get-Process "Docker Desktop" -ErrorAction SilentlyContinue
```

If not running: start Docker Desktop, wait for the whale icon to settle.

```powershell
docker info --format '{{.ServerVersion}}'
```

Must print a version. If it errors, Docker isn't up — wait, do not proceed.

## 2. Runtime up (3 min)

```powershell
cd "C:\Users\mdrum\Desktop\AgentID Hackathon\agntid-python"
docker compose up -d
Start-Sleep -Seconds 20
```

If the image is missing (`denied` from ghcr.io):

```powershell
gh auth token | docker login ghcr.io -u SilverClover49 --password-stdin
docker compose up -d
```

## 3. Connected to control plane (CRITICAL)

```powershell
(Invoke-WebRequest -Uri "http://localhost:8080/api/status" -UseBasicParsing).Content |
  ConvertFrom-Json | Select-Object connected, runtime_id, policy_count
```

Must show `connected=True`. If `False`:

- Open http://localhost:8080
- If it asks for a Bootstrap Token: portal, Runtimes, Add Runtime,
  **Generate Bootstrap Token**, click **"Show token"** — the value is MASKED until you do
- Paste, click Connect

Certificate is valid until 2026-12-28, so it should not be the problem.

## 4. Tools still approved

Open the portal, Access Control, Tools. `demo.add_numbers` must not be `PENDING_REVIEW`.
If it reverted, approve it with a reason of at least 16 characters (the form enforces this).

## 5. Smoke test

```powershell
$env:AGNTID_MCP_URL="http://localhost:8082/mcp"; $env:PYTHONUTF8="1"
.\.venv\Scripts\python.exe experiments\prohibition_sweep.py
```

Expect 7 lines with `elig=3 rel=1`. If you see `elig=None`, the control plane is
unreachable — go back to step 3.

## 6. Rehearse the timing

```powershell
.\.venv\Scripts\python.exe experiments\prohibition_sweep.py
```

Each run takes ~15-20 s because every scenario costs ~2.4 s of intent preparation.
Two runs back to back is ~40 s of screen time. **Know this before you present** — if you
narrate over dead air you'll look rattled. Either narrate while it runs, or have the
output pre-run in a second window and show it after.

## 7. Teams setup

- Share the **terminal window only**, not the full desktop — hides notification popups
- Increase terminal font size (`Ctrl` + `+`) so the table is readable on the call
- Close Slack, email, and anything that can pop a notification
- Test screen share before the call starts
- Have `SPEAK_SCRIPT.md` open on a second monitor or your phone, not on the shared screen

## 8. Fallback if the demo breaks

Recorded output exists. Keep these open in tabs:

- `experiments/results.md` — the matrix table
- `LATENCY_FINDINGS.md` — the latency table
- `experiments/repeat_runs.md` — four consecutive runs

If the runtime fails on stage, say plainly "the runtime isn't coming up, so I'll show the
captured runs" and keep going. That reads as competence, not failure.

## Timing note

Intent prep is 2.3 s per scenario. A full sweep is ~16 s. Do not plan a demo that needs
three sequential runs inside a 3-minute slot without accounting for ~50 s of waiting.
