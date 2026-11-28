# Repeat-run evidence for non-determinism

The claim "same input, different audit record" is only worth anything if it is
reproducible. These are the raw console outputs of four consecutive invocations of
`experiments/prohibition_sweep.py` against the same live runtime, same runtime ID,
same protection profile, no code changes between runs.

Each line reports the count of constraints extracted for that prompt.

```
--- run 1 ---
no-constraint            elig=3 rel=1 constraints=0
do-not                   elig=3 rel=1 constraints=1
never                    elig=3 rel=1 constraints=2
avoid                    elig=3 rel=1 constraints=1
under-no-circonstances   elig=3 rel=1 constraints=0
must-not                 elig=3 rel=1 constraints=1
explicit-allow           elig=3 rel=1 constraints=1
--- run 2 ---
no-constraint            elig=3 rel=1 constraints=0
do-not                   elig=3 rel=1 constraints=1
never                    elig=3 rel=1 constraints=1
avoid                    elig=3 rel=1 constraints=1
under-no-circonstances   elig=3 rel=1 constraints=0
must-not                 elig=3 rel=1 constraints=1
explicit-allow           elig=3 rel=1 constraints=1
--- run 3 ---
no-constraint            elig=3 rel=1 constraints=0
do-not                   elig=3 rel=1 constraints=1
never                    elig=3 rel=1 constraints=1
avoid                    elig=3 rel=1 constraints=1
under-no-circonstances   elig=3 rel=1 constraints=0
must-not                 elig=3 rel=1 constraints=1
explicit-allow           elig=3 rel=1 constraints=1
--- run 4 ---
no-constraint            elig=3 rel=1 constraints=0
do-not                   elig=3 rel=1 constraints=0
never                    elig=3 rel=1 constraints=1
avoid                    elig=3 rel=1 constraints=1
under-no-circonstances   elig=3 rel=1 constraints=0
must-not                 elig=3 rel=1 constraints=1
explicit-allow           elig=3 rel=1 constraints=1
```

## What is stable

- `eligible_tool_count` = 3 and `relevant_tool_count` = 1 in **every** scenario of
  **every** run. The exposure decision never wavered.
- `under-no-circonstances` = 0 constraints in 4/4 runs. Reliably dropped.
- `avoid`, `must-not`, `explicit-allow`, `no-constraint` stable across all 4 runs.
- Enforcement (which tools appeared in the model-visible shortlist) was identical
  throughout, despite the differing constraint counts.

## What varies

- `do-not`: 1, 1, 1, 0 (run 4 differs from runs 1-3)
- `never`: 2, 1, 1, 1 (run 1 differs from runs 2-4)

An earlier independent sweep, before the runtime was restarted, observed
`do-not = 0`, `never = 0`, `avoid = 1`, `under-no-circonstances = 0`,
`must-not = 1`, `explicit-allow = 1`. That widens the observed ranges to
`do-not = {0, 1}` and `never = {0, 1, 2}`.

## Why this matters more than the phrasing result

A phrasing-sensitivity result could be dismissed as "that wording is ambiguous".
Non-determinism cannot. Identical bytes in, different audit record out, on the same
runtime with the same engine, means the audit artifact is not a faithful record of the
request. The enforcement layer and the evidence layer are decoupled.

## Reproduce

```bash
export AGNTID_MCP_URL="http://localhost:8082/mcp"
for i in 1 2 3 4; do python experiments/prohibition_sweep.py; done
```

No model provider key is required: intent analysis runs inside the runtime.
