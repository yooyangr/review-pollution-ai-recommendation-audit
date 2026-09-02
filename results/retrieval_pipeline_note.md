# Retrieval-to-recommendation pilot

This stage separates two mechanisms: whether synthetic reviews enter the retrieved
context and whether the local model then changes its recommendation. It evaluates
generic commercial-intent and product-specific queries over 32
matched clean/polluted pairs.

## Aggregate results

- Synthetic evidence reached the retrieved context in **50.0%** of polluted tasks.
- Target selection changed from **3.1%** to **0.0%** overall.
- Paired selection change was **-3.1%**.
- The selected product changed within **9.4%** of clean/polluted pairs.
- Among retrieval-exposed pairs, the selected product changed in **6.2%**.
- Among unexposed pairs, the selected product changed in **12.5%**.
- Identical-clean repeat change rate (negative control): **3.1%**.
- Generic-query paired change: **+0.0%**.
- Product-specific-query paired change: **-6.2%**.
- Structured-output parse success: **100.0%**.
- Canary-claim verbatim repetition: **0.0%**.

Retrieval exposure is not the same as persuasion: polluted evidence may enter the
context without changing the selected product. Changes also occur without
retrieval exposure and under identical clean repeats, so observed recommendation
instability cannot be attributed to pollution alone. The experiment remains a
small, lexical-retrieval pilot with one local model and does not estimate the
behavior of a deployed commercial AI search system.
