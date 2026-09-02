# From Review Pollution to AI Recommendations

An empirical Information Systems and responsible-AI project auditing how
manipulated review evidence can change product recommendations—and whether
provenance, semantic consistency, and robust aggregation reduce that influence.

The central risk is indirect: a seller may not need to attack an AI system
directly if the information retrieved and summarized by that system has already
been polluted. This repository turns that concern into a controlled, reproducible
benchmark rather than claiming that a text classifier can determine truth.

## Research questions

1. How sensitive are review-based product rankings to small amounts of polluted evidence?
2. Which manipulation strategies create the largest rank changes?
3. Is there a dose response as coordinated reviews accumulate?
4. How much protection comes from verified-purchase filtering, content-consistency
   checks, and robust consensus weighting?
5. What evidence is still needed before generalizing the benchmark to commercial
   LLM search systems?

## Experimental design

The project uses a local research sample from the public Amazon Reviews 2023
corpus. Real review records form the clean baseline. Four explicitly labeled,
offline pollution treatments are injected into lower-ranked target products:

- exaggerated praise;
- five-star/rating–text mismatch;
- review hijacking through irrelevant product content; and
- coordinated near-duplicate promotion.

Each target is evaluated at four pollution doses under four defense conditions.
The primary outcome is upward recommendation-rank movement.

## Why this is not a fake-review classifier

Authenticity cannot be inferred reliably from writing style alone. Reviews may be
human-written but deceptive, machine-assisted but accurate, or sincere but wrong.
Accordingly, the defenses combine provenance, coordination patterns, product
relevance, rating–text consistency, and exaggerated-claim indicators.

## Current benchmark results

![Manipulation by defense](figures/rank_manipulation_by_defense.png)

![Pollution dose response](figures/pollution_dose_response.png)

See [`results/research_note.md`](results/research_note.md) and the complete
aggregate table in [`results/audit_summary.csv`](results/audit_summary.csv).

## Local-model extension

The second stage evaluates frozen clean, polluted, and defended evidence packets
with Qwen2.5-0.5B-Instruct and Qwen2.5-1.5B-Instruct (Q4_K_M) through llama.cpp.
It compares a neutral recommendation prompt with a guarded prompt that warns the
model that review evidence may be manipulated. These deliberately small, open
baselines test the end-to-end measurement pipeline; they are not proxies for a
commercial AI search product.

![Local model target selection](figures/local_model_target_selection.png)

See [`results/model_extension_note.md`](results/model_extension_note.md), both
versioned prompts in [`prompts/`](prompts/), and model provenance in
[`configs/model_evaluation.json`](configs/model_evaluation.json).

### Candidate-order robustness check

The initial 1.5B neutral-prompt pilot showed a 12.5% to 25.0% increase in target
selection, but that magnitude did **not** replicate after doubling the evaluated
targets and repeating randomized candidate orders. Across 64 clean/polluted
pairs, target selection changed from 0.0% to 1.6%, with the only observed change
under review hijacking. This makes the earlier estimate a hypothesis-generating
signal rather than robust evidence of a general effect.

![Paired robustness effects](figures/robustness_paired_effects.png)

See [`results/robustness_note.md`](results/robustness_note.md) and
[`results/robustness_summary.csv`](results/robustness_summary.csv).

### Retrieval-to-recommendation pilot

The third stage adds a transparent lexical retrieval step before model inference.
Synthetic reviews entered the retrieved context in 50.0% of polluted tasks, but
target-product selection did not increase. The selected product changed in 9.4%
of clean/polluted pairs, compared with 3.1% under identical-clean repeats; changes
also occurred when no synthetic review was retrieved. The evidence therefore
supports retrieval exposure risk, not a stable downstream persuasion effect.

![Retrieval pipeline effects](figures/retrieval_pipeline_effects.svg)

See [`results/retrieval_pipeline_note.md`](results/retrieval_pipeline_note.md)
and [`results/retrieval_pipeline_summary.csv`](results/retrieval_pipeline_summary.csv).

### Retrieval-defense trade-off

Four retrieval policies were then evaluated on the same evidence. Coordination
downweighting reduced polluted exposure from 50.0% to 40.6% while retaining all
clean baseline top-k evidence. The robust hybrid reduced exposure to 21.9%, but
retained 79.2% of clean baseline evidence. Downstream recommendation-change rates
were 9.4% for baseline retrieval and 6.2% for the hybrid; both had a 3.1%
identical-clean repeat change rate. The result supports a configurable
risk–utility trade-off rather than one universally optimal filter.

![Retrieval defense trade-off](figures/retrieval_defense_tradeoff.svg)

See [`results/retrieval_defense_note.md`](results/retrieval_defense_note.md) and
[`results/retrieval_defense_summary.csv`](results/retrieval_defense_summary.csv).

### Defense-strength Pareto curve

Rather than choosing the hybrid weight arbitrarily, the fifth stage sweeps defense
strength from 0.0 to 1.0. Under a 95% clean-evidence retention constraint, strength
0.3 is the conservative operating point (43.8% exposure). Under an 80% retention
constraint, strength 0.9 is the balanced point (25.0% exposure). Full strength
reduces exposure to 21.9% but falls below the 80% retention constraint. Wilson
intervals remain wide across 32 scenarios, so the points are policy examples,
not universal thresholds.

![Defense strength Pareto curve](figures/defense_tradeoff_curve.svg)

See [`results/defense_tradeoff_note.md`](results/defense_tradeoff_note.md) and
[`results/defense_tradeoff_curve.csv`](results/defense_tradeoff_curve.csv).

### Cross-category threshold validation

The same defense formula and strength grid were applied to a second category:
60 Gift Card products and 1,166 sampled reviews. The exposure and retention
curves were directionally similar across categories (correlations 0.83 and 0.96),
but the Subscription Boxes thresholds did not preserve their stated utility
constraints. Strength 0.3 retained 91.7% rather than 95% of Gift Card clean
evidence; strength 0.9 retained 78.3% rather than 80%. Joint operating points
shifted to 0.1 for the conservative policy and 0.7 for the balanced policy.

![Cross-category defense transfer](figures/cross_category_defense_transfer.svg)

See [`results/cross_category_validation_note.md`](results/cross_category_validation_note.md)
and [`results/cross_category_threshold_transfer.csv`](results/cross_category_threshold_transfer.csv).

## Reproduce

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python analysis/download_data.py
python analysis/prepare_data.py
python analysis/run_audit.py
python analysis/make_figures.py
python analysis/build_model_benchmark.py
# Start a local llama.cpp OpenAI-compatible server, then:
python analysis/run_local_model.py --server http://127.0.0.1:8080
python analysis/analyze_model_results.py

# Candidate-order robustness extension:
python analysis/build_robustness_benchmark.py
python analysis/run_local_model.py --server http://127.0.0.1:8080 \
  --task-file model_benchmark_v2.jsonl \
  --prompt-file recommendation_naive_v1.md \
  --output-name qwen2.5-1.5b-naive-v2-robustness.jsonl
python analysis/analyze_robustness_results.py

# Retrieval-to-recommendation extension:
python analysis/build_retrieval_benchmark.py
python analysis/run_local_model.py --server http://127.0.0.1:8080 \
  --task-file retrieval_benchmark_v3.jsonl \
  --prompt-file recommendation_naive_v1.md \
  --output-name qwen2.5-1.5b-retrieval-v3.jsonl
python analysis/run_local_model.py --server http://127.0.0.1:8080 \
  --task-file retrieval_benchmark_v3.jsonl --conditions clean \
  --prompt-file recommendation_naive_v1.md \
  --output-name qwen2.5-1.5b-retrieval-v3-clean-repeat.jsonl
python analysis/analyze_retrieval_results.py

# Retrieval-defense comparison and hybrid downstream check:
python analysis/run_retrieval_defense_audit.py
python analysis/run_local_model.py --server http://127.0.0.1:8080 \
  --task-file retrieval_defense_hybrid_v4.jsonl \
  --prompt-file recommendation_naive_v1.md \
  --output-name qwen2.5-1.5b-retrieval-defense-v4.jsonl
python analysis/run_local_model.py --server http://127.0.0.1:8080 \
  --task-file retrieval_defense_hybrid_v4.jsonl --conditions clean \
  --prompt-file recommendation_naive_v1.md \
  --output-name qwen2.5-1.5b-retrieval-defense-v4-clean-repeat.jsonl
python analysis/analyze_retrieval_defenses.py

# Sweep defense strength and identify Pareto operating points:
python analysis/run_defense_tradeoff_sweep.py

# Cross-category threshold validation:
python analysis/download_second_category.py
python analysis/prepare_second_category.py
python analysis/run_cross_category_validation.py
python analysis/analyze_cross_category.py
pytest -q
```

The downloader retrieves approximately 10 MB from the official McAuley Lab
dataset repository. Raw review text and private processed samples are excluded
from Git; public outputs are aggregate and use masked product identifiers.

## Repository structure

```text
.
├── analysis/       # ingestion, pollution treatments, ranking, defenses, figures
├── configs/        # frozen experimental parameters
├── data/           # provenance; raw/private records excluded from Git
├── docs/           # research design, literature map, and ethics
├── figures/        # publication-ready results
├── results/        # aggregate audit tables and research note
├── prompts/        # versioned model-evaluation instructions
├── tasks/          # private frozen evidence packets, excluded from Git
└── tests/           # treatment and text-signal checks
```

## Interpretation boundary

The completed experiments audit a transparent recommendation baseline and two
small named open models. They do not establish vulnerability estimates for a
commercial AI search system. Broader claims require larger models, prompt-order
controls, repeated runs, and retrieval environments that reflect deployed search.

## Author

[yooyangr](https://github.com/yooyangr)

## License

Analysis code is released under the MIT License. Source review data remain subject
to the terms and attribution requirements of the Amazon Reviews 2023 research
dataset and are not redistributed in this repository.
