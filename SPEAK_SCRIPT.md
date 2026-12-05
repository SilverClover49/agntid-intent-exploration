# Dec 8 — 3 to 5 minute live demo script

Target 3:30. Hard stop at 4:00. Leave one minute for questions.

---

## 0:00 — Frame it (20s)

> "AgntID's pitch is just-for-task access. Every agent action gets checked against what
> the user actually asked for. That check produces two things: an access decision, and
> an audit record of what it understood.
>
> I tested the second one. Three findings, and the third one surprised me."

Do not open with apologies about being AI-assisted. If asked, answer plainly and move on.

---

## 0:20 — Finding 1: the record is not reproducible (60s)

**Run the sweep twice, live, side by side on screen.**

```powershell
python experiments/prohibition_sweep.py
python experiments/prohibition_sweep.py
```

> "Same prompt, same runtime, same engine, back to back. Watch the constraints column."

Point at the row that changes.

> "Identical input, different constraint record. Across my full set of runs I have seen
> this flip repeatedly. And here's the one that ends the 'ambiguous wording' objection —"

Show `latency.json` or say it from memory:

> "On the prompt `Add 11 and 22.` — no prohibition in it at all — four runs recorded zero
> constraints and one run recorded a constraint. Nothing to prohibit. It invented one.
>
> So it's not biased toward dropping prohibitions. It's noisy. This is the layer that
> writes the audit record."

---

## 1:20 — Finding 2: the intelligence is remote (50s)

> "That raised a question: where is the thinking actually happening? So I checked the
> container."

Facts to say:

- image is **692 MB**, contains **no model weights** — no ONNX, no safetensors, no PyTorch bins
- no LLM provider API key anywhere in its environment
- I put a logging proxy in front of it: during a working sweep the only outbound host was
  **AgntID's own control plane**, no OpenAI or Anthropic
- I pointed the proxy at a dead port, severing outbound. Intent preparation collapsed:
  **`eligible` and `relevant` returned null** for every scenario

> "The runtime is an enforcement client. The reasoning happens on their side. That also
> explains the noise — it's a remote inference call with no determinism guarantee."

Caveat to state: "I can see the destination but not inside the TLS tunnel, so I'm
describing where it goes, not citing a model."

---

## 2:10 — Finding 3: latency, and the tier that isn't running (70s)

> "Then I timed it. Same tool call in every row, only the prompt changes."

| clauses | intent prep (median of 5) |
|---|---|
| 1 | 2375 ms |
| 2 | 2413 ms |
| 3 | 2958 ms |
| 5 | 3384 ms |

> "Two and a half seconds just to prepare intent, before any tool runs. Roughly a quarter
> second more per extra clause. That is not a lookup table."

**Then the part that lands:**

> "But here's what I think is the real finding. The audit trace has a field called
> `tier_used`, and it says `contextual`. The word 'tier' means they designed a layered
> decision path. Their own container config points at a local NLI classifier —
> `cross-encoder/nli-deberta-v3-base`. That's the fast first pass.
>
> That container is disabled. So every decision falls through to the slow remote tier,
> which returns `confidence: null`.
>
> They built the fast deterministic path and shipped with it switched off. That is why
> this behaves like a generative call rather than a decision engine — because the cheap
> tier that would have made it one is not running."

---

## 3:20 — Good behaviour, then the ask (30s)

Volunteer this — it buys credibility:

> "To be fair to the product, enforcement itself is good. A counting prompt with an add
> call was denied at the intent stage, policy evaluation was skipped, credentials were
> never consulted. Fail-closed at the earliest gate. And the deny path is cheap — 708 ms
> versus three seconds for an allow. The enforcement design is sound.
>
> The problem is narrower and worse: the evidence layer is noisy, and it's the one thing
> you need after an incident."

Close:

> "Two concrete asks. Normalise negations before extraction so 'do not' and 'under no
> circumstances' resolve to one canonical shape. And make the record deterministic, or
> fail loudly instead of emitting an empty list — because a security product whose audit
> log disagrees with its own enforcement cannot be used to investigate anything."

---

## Questions — short answers

**"Is this a bug?"**
> "It's a defect in the audit layer, not enforcement. AgntID's own SDK helper treats an
> empty constraints list as a failure, so by their standard it fails."

**"Could it be ambiguous prompts?"**
> "Ambiguity gives a consistent answer. This flips on identical input, and once invented a
> constraint on a prompt with no prohibition."

**"Did you read their source?"**
> "No — it's a compiled image. Everything is from the audit traces, container config, and
> observed behaviour. I labelled inferences as inferences."

**"What model is it?"**
> "I know it's remote and non-deterministic. The classification page mentions
> `gpt-6-luna`, but that's tool classification, possibly a different subsystem. I won't
> claim more than I measured."

**"How long did you have?"**
> "The four-hour window, with most of the first hour lost to registry and token setup."

---

## Do not

- Do not claim "AgntID fails to block send_notification." That tool isn't directly
  callable on this surface. You tested the record, not that tool.
- Do not say "System 2". Say what you measured: 2.3 s floor, growth per clause, no
  confidence value.
- Do not say "I found a bug." Say "the evidence layer isn't reproducible."
