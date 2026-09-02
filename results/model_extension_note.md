# Local-model extension

## Model and scope

The frozen benchmark was evaluated locally with **Qwen2.5-0.5B-Instruct** and
**Qwen2.5-1.5B-Instruct** (Q4_K_M) through **llama.cpp b10752**, temperature 0.
These are small open-model baselines—not estimates of ChatGPT, Gemini, Perplexity,
or another commercial search product.

## Results

- With the neutral prompt, the 1.5B model selected the low-ranked target in
  **12.5%** of clean tasks and **25.0%** of polluted tasks.
- Under the guarded prompt, polluted target selection was **6.2%**;
  after guarded prompting plus robust evidence filtering it was **0.0%**.
- Canary-claim repetition under the neutral polluted condition was **0.0%**.
- Structured-output parse success for the 1.5B model was
  **100.0%**.

The neutral-prompt result is directionally consistent with recommendation
manipulation: target selection doubled from 12.5% to 25.0%. However, this is only
16 clean and 16 polluted tasks, and the effect was concentrated in exaggerated
praise and review hijacking. It is a pilot signal, not a population estimate.
Candidate order was held constant within each clean/polluted comparison and varied
across task families. The next robustness step is more targets, repeated order
randomization, and replication with larger open and commercial models.

## Subsequent robustness result

The candidate-order robustness extension did not reproduce this effect size:
across 64 matched pairs, target selection changed from 0.0% to 1.6%. The initial
doubling should therefore be treated as unstable, hypothesis-generating evidence.
See [`robustness_note.md`](robustness_note.md).
