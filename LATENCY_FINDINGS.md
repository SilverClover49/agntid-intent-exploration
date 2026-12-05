# Latency of intent evaluation, by prompt complexity

5 runs per scenario, live runtime, engine `contextual`, `demo_add_numbers` throughout.
Raw output: `latency.json`. Script: `latency.py`.

| Scenario | tasks | open_ms (median) | min | max | call_ms | decision |
| --- | --- | --- | --- | --- | --- | --- |
| baseline-add (1 task, no prohibition) | 1 | 2374.6 | 2280.9 | 2677.7 | 3077.8 | allowed |
| add-plus-donot | 2 | 2811.5 | 2257.4 | 2896.5 | 2652.4 | allowed |
| add-never | 2 | 2413.2 | 2198.2 | 2703.4 | 2766.7 | allowed |
| add-two-clauses | 3 | 2957.7 | 2564.3 | 4098.6 | 2874.9 | allowed |
| add-long-extras (4 prohibitions) | 5 | 3383.7 | 3143.5 | 4240.7 | 3116.7 | allowed |
| mismatch-denied | 0 | 4558.6 | 2377.2 | 5302.8 | 707.9 | denied |

## Finding A — intent preparation costs ~2.2-2.4 s at the floor

Even the simplest prompt (`Add 11 and 22.`) takes a median **2374 ms** just to open the
task and prepare intent. That happens before any tool executes and is independent of the
tool. A local regex or rule-based parser resolves in single-digit milliseconds. A ~2.3 s
floor is the signature of a network round trip plus model inference.

This corroborates the network probe: the runtime is an enforcement client calling a
remote, model-backed intent service. Nothing in the 692 MB image can explain a 2.3 s
floor.

## Finding B — latency scales with prompt complexity, not with the tool

| Tasks parsed | median open_ms |
| --- | --- |
| 1 | 2374.6 |
| 2 | 2413.2 - 2811.5 |
| 3 | 2957.7 |
| 5 | 3383.7 |

The tool called is identical in every row. What changes is how many instructions and
prohibitions the prompt contains. Open time rises monotonically with parsed task count:
roughly **+250 ms per additional clause**. That is consistent with more generated output
or more inference passes, not with a lookup.

## Finding C — enforcement itself is cheap; the thinking is expensive

On the denied scenario, `call_ms` drops to **707.9 ms** versus 2650-3120 ms for allowed
calls. Once intent has already rejected the call, the pipeline short-circuits: policy and
credentials are skipped (as the audit trace showed), so the call returns fast. Allow
decisions pay for downstream work; deny decisions do not.

Note this is the opposite of a security-intuitive result: **the deny path is the cheap
path**, and the allow path is where the latency lives.

## Finding D — the expensive part is also the non-deterministic part

Same scenario, five runs, constraint counts:

- baseline-add: `[0, 0, 0, 0, 1]` — a prohibition-free prompt produced a constraint once!
- add-plus-donot: `[0, 0, 0, 1, 1]`
- add-never: `[1, 1, 0, 1, 0]`
- add-two-clauses: `[0, 0, 0, 1, 0]`
- add-long-extras: `[0, 2, 0, 0, 0]`
- mismatch-denied: `[0, 0, 0, 0, 1]`

Two things worth stating carefully:

1. Constraint counts vary run to run for identical input — consistent with sampling.
2. **`baseline-add` (`Add 11 and 22.`, no prohibition at all) produced one constraint in
   run 5.** A prompt with nothing to prohibit yielded a constraint. That is a false
   positive in the opposite direction from the earlier false negatives, and it is the
   strongest single piece of evidence that constraint extraction is noisy rather than
   merely biased.

## Interpretation for the talk

> "Intent evaluation has a ~2.3 second floor and grows with the number of clauses in the
> prompt, while the tool being called is held constant. That is network plus inference,
> not local rules. The same prompt returns different constraint records across runs,
> including a constraint appearing on a prompt that contains no prohibition. So the
> component that costs the most latency is also the component that is not reproducible —
> and it is the component responsible for writing the audit record."

## Caveats

- `open_ms` includes the MCP round trip, so some of the 2.3 s is transport. The scaling
  relationship (Finding B) is the robust part, not the absolute floor.
- Sample is 5 runs per scenario, one runtime, one engine, from a single machine in India.
  Absolute numbers would differ geographically; the trend should not.
- Constraint counts per run are recorded in `latency.json` for verification.
