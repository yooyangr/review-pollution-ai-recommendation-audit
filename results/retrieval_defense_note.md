# Retrieval-defense evaluation

Four retrieval policies were compared on the same clean and polluted evidence:
lexical baseline, provenance reranking, coordination-aware downweighting, and a
robust hybrid. The primary design constraint is to reduce synthetic-review
exposure without discarding most clean baseline evidence.

## Retrieval trade-off

- Baseline polluted exposure: **50.0%**.
- Robust-hybrid polluted exposure: **21.9%**.
- Exposure reduction: **28.1 percentage points**.
- Robust-hybrid clean evidence retained: **79.2%**.
- Coordination-only exposure: **40.6%**, while retaining
  **100.0%** of clean baseline evidence.

## Downstream local-model check

- Baseline clean/polluted recommendation-change rate: **9.4%**.
- Robust-hybrid clean/polluted recommendation-change rate: **6.2%**.
- Baseline identical-clean repeat change rate: **3.1%**.
- Robust-hybrid identical-clean repeat change rate: **3.1%**.
- Baseline excess change above its clean-repeat control: **6.2%**.
- Robust-hybrid excess change above its clean-repeat control: **3.1%**.
- Baseline target-selection change: **-3.1%**.
- Robust-hybrid target-selection change: **+3.1%**.

The retrieval metrics identify a risk–utility trade-off; the downstream figures
remain descriptive because the model sample is small and model-output instability
was observed in the preceding negative-control experiment.
