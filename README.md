# Exploratory Audit of Review Pollution in AI-Assisted Recommendations

In the first ranking experiment, adding ten reviews moved the targeted products up **18.85 places** on average. I later limited a local shopping assistant to three reviews per product. Synthetic reviews reached the assistant in 16 of 32 tasks. Across those 32 pairs it chose the target once on the original evidence and never after the additions.

I went back to the reviews the assistant saw. If a filter kept out a promotional review, would it also remove the only warning about a late delivery? I followed the evidence from the product ranking through retrieval to the model’s choice, then checked which details survived filtering.

## Experimental design

I used [Amazon Reviews 2023](data/README.md) to run the comparisons offline. The first sample contained 1,154 reviews from 60 Subscription Boxes product families. I later added 1,166 reviews from 60 Gift Cards families to check whether the same filter settings transferred. A family can include several listings.

Throughout the experiments, *clean* means the source records before any additions. I did not verify the experiences described in those records. I added four types of synthetic reviews to local copies of the data.

- Exaggerated praise for the target product
- A five-star rating paired with a negative account
- Praise for an unrelated product, labeled `review_hijacking` in the code
- Coordinated promotion using similar wording across reviews

The [research design](docs/research_design.md) describes which comparisons held the products, their order and the review budget fixed. The [scoring rules](docs/parameter_rationale.md) use purchase flags, helpful votes, repeated wording and consistency checks. None of these signals establishes whether a review is true.

## Ranking and parameter sensitivity

For each of the 20 lowest-ranked families, I added one, three, five or ten reviews and measured how far the product moved under each ranking rule. At the highest dose, weighting reviews by several credibility signals reduced the mean gain from 18.85 to 3.70 places across the four treatments.

A simpler content filter sometimes made the gain larger. Under coordinated promotion, the targets rose 31.40 places with that filter and 29.10 without it. All 200 promotional additions passed the filter. Of the 362 source reviews for those targets, 51 did not.

![Mean rank gains under four ranking rules for each type of added review](figures/rank_manipulation_by_defense.png)

![Mean rank gain at four doses of coordinated promotion](figures/pollution_dose_response.png)

The weights and thresholds were choices I made in constructing the ranking. Across six parameter settings, the largest change in mean rank gain relative to the default was 21 places. Giving more weight to sentiment reversed the direction of two comparisons involving five-star ratings with negative text. Two other settings each changed one of the 20 targets.

[Ranking results](results/research_note.md) · [Aggregate table](results/audit_summary.csv) · [Parameter sensitivity](results/parameter_sensitivity_note.md) · [Sensitivity estimates](results/parameter_sensitivity_summary.csv)

## Local-model recommendations

A higher rank left open whether an assistant would choose the product. I put each target alongside four alternatives and kept the prompt, candidates and order fixed within each clean and polluted pair. I ran Qwen2.5-0.5B-Instruct and Qwen2.5-1.5B-Instruct locally. The smaller model named an available candidate in only 56 of 96 responses to the guarded prompt. I used the 1.5B model for the subsequent comparisons.

With the neutral prompt, the 1.5B model chose the target in **2 of 16 clean tasks and 4 of 16 polluted tasks**. The two additional selections doubled the rate from 12.5% to 25.0%. One followed exaggerated praise. The other followed praise for an unrelated product.

![Target selections by treatment in the initial neutral-prompt comparison](figures/local_model_target_selection.png)

[Model results](results/model_extension_note.md) · [Prompts](prompts/) · [Model settings](configs/model_evaluation.json)

### Candidate-order robustness

The first 1.5B comparison covered four targets. I expanded the set to eight and tried two candidate orders for each treatment. Across 64 pairs, the assistant chose the target zero times on clean evidence and once on polluted evidence. Its recommendation changed in 11 pairs, usually from one competitor to another.

The larger increase in the first comparison did not persist. Since both the targets and their arrangements changed, I could not attribute the difference to order alone.

![Paired changes in target selection across the two candidate orders](figures/robustness_paired_effects.png)

[Candidate-order results](results/robustness_note.md) · [Paired estimates](results/robustness_summary.csv)

### Retrieval before recommendation

In both comparisons, the target had five more reviews on display after the additions. To hold space constant, I let a lexical retriever select **three reviews per product** from each pool. The assistant saw up to 420 characters of each review.

Synthetic reviews reached 16 of 32 polluted packets. The assistant changed its choice in three pairs. In two of those, no synthetic review appeared in the packet. I checked the original reviews in both pairs. In one, their order had changed. In the other, the retriever had selected a different set. Adding records can change the term frequencies used to score every review in the pool.

Repeating the same clean input also changed one choice in 32. With so few switches, the evidence for a change in what reached the model was clearer than the evidence for persuasion.

![Exposure to synthetic reviews and changes in the selected product](figures/retrieval_pipeline_effects.svg)

[Retrieval results](results/retrieval_pipeline_note.md) · [Results by treatment and query](results/retrieval_pipeline_summary.csv)

### Retrieval defenses

I compared four ways to fill the same three slots. On polluted inputs I counted packets containing at least one synthetic review. On clean inputs I counted how many of the original lexical selections each method kept.

| Retrieval rule | Polluted packets exposed | Clean review positions retained |
| --- | ---: | ---: |
| Lexical | 16/32 | 100.0% |
| Purchase and helpfulness signals | 15/32 | 93.3% |
| Downweight repeated wording | 13/32 | 100.0% |
| Hybrid | 7/32 | 79.2% |

The hybrid combined purchase, consistency and repetition signals. It let synthetic reviews into seven of the 32 packets. It also replaced about one in five original reviews. With this filter the assistant changed its recommendation in two of 32 pairs and in one of 32 identical clean repeats.

![Exposure and clean review retention under the four retrieval rules](figures/retrieval_defense_tradeoff.svg)

[Defense comparison](results/retrieval_defense_note.md) · [Retrieval estimates](results/retrieval_defense_summary.csv) · [Model outcomes](results/retrieval_defense_model_summary.csv)

### Defense strength and cross-category transfer

I varied the weight on the hybrid score from 0 to 1 in steps of 0.1. Among the settings that kept at least 95% of the original review positions, strength 0.3 had the lowest exposure in Subscription Boxes. It let synthetic reviews into 14 of 32 packets. At an 80% floor, strength 0.9 reduced that count to eight.

![Exposure and review retention as the hybrid weight increases](figures/defense_tradeoff_curve.svg)

I carried both settings into Gift Cards. They retained 91.7% and 78.3% of the original positions, missing both floors. Across the eleven strengths the two categories had similar exposure and retention curves, with correlations of 0.83 and 0.96. That similarity gave little guidance about where to set a particular threshold.

Requiring both categories to meet the floors moved the choices to 0.1 and 0.7. I selected those settings on the same families that had revealed the transfer problem.

![Transfer of the two filter settings from Subscription Boxes to Gift Cards](figures/cross_category_defense_transfer.svg)

[Strength comparison](results/defense_tradeoff_note.md) · [Pareto curve](results/defense_tradeoff_curve.csv) · [Transfer results](results/cross_category_validation_note.md) · [Thresholds](results/cross_category_threshold_transfer.csv)

### Which reviews did the filter leave out?

When I went back to the packets behind the 79.2% figure, I found that the same four competitors appeared beside every target. Counting each target and query once left 120 review positions. The hybrid kept 95. The 25 replacements involved just **eight different reviews**.

Ten distinct reviews filled the openings left by those [eight outgoing reviews](results/retention/historical_overlap.csv).

Two of those reviews accounted for six appearances of warnings about damaged or missing items. All six disappeared. One incoming review mentioned a missing item, but only after character 420. The assistant would never have seen that passage.

I then asked whether keeping the same number of reviews meant keeping the same evidence for different shopping needs. I set aside the original families for development and evaluated retrieval on **25,000 reviews from 511 held-out families**. I kept three slots per family and considered ten requests per category. This comparison ended at retrieval.

| Held-out families | Overall retention | Mention retention | Paired gap in percentage points (95% interval) |
| --- | ---: | ---: | ---: |
| Subscription Boxes (129) | 79.07% | 81.20% | −2.07 [−6.31, 2.38] |
| Gift Cards (382) | 79.49% | 73.58% | +5.16 [0.56, 9.72] |

The overall column includes every family. On the pairs used for the gap, the [two retention rates](results/retention/gaps.csv) were 79.13% and 81.20% for boxes and 78.74% and 73.58% for cards.

Overall retention counts how many original reviews remained. Mention retention counts only the original reviews that mentioned the requested attribute in the first 420 characters. Only 610 of 5,110 family–request pairs had a visible match in the original three reviews. For the paired gap I used those same pairs for both rates and subtracted mention retention from overall retention. The paired comparison includes 123 box families and 185 card families. I averaged within each family first and resampled whole families 4,000 times within each category.

For gift cards, overall retention exceeded mention retention by an average of 5.16 percentage points on the matched pairs. For boxes, the interval included zero. Both averages conceal considerable variation. In 80 gift card families, at least one original review matched a request and the filter kept two of the three reviews. Of those families, 34 kept every original match and 26 lost them all.

![Overall and need-specific retention for the same product families, with the distribution of paired differences](figures/retention/retention_gap.svg)

The distinction mattered when choosing a filter. A weight of 0.6 selected on development data met the 80% average retention floor in both held-out categories. Four box requests and three card requests still fell below 80% for reviews mentioning the requested attribute.

### What changed when the shopper specified a need?

I first kept the retrieved reviews fixed and varied the need I looked for. Then I let the shopper's words change which reviews came back. Where the pool contained a visible match, adding the request to hybrid retrieval raised the average coverage of these needs from **44.9% to 59.2%** for boxes and **18.4% to 42.6%** for cards.

The retrieval query and the rules I used to identify a match sometimes relied on the same words. When I excluded clauses containing newly added query terms, the advantage disappeared in both categories. That check can also remove useful passages. And even a direct match can mislead. A review about ordering a gift card online may say nothing about whether it worked online.

![Coverage for individual requests with and without the shopper's words in the query](figures/retention/coverage.svg)

[Evidence retention results](results/evidence_retention_note.md) · [Packet reconstruction](docs/retention_replication.md) · [Measures](docs/retention_measures.md) · [Paired estimates](results/retention/gaps.csv) · [Filter settings](results/retention/operating_points.csv) · [Figures](docs/retention_figures.md)

### When did the last mention disappear?

Keeping two of three reviews says little about which two survived. For a shopper worried about a damaged box, the third review might have been the only one that mentioned damage. An incoming review could also describe the same problem.

For each packet that started with a match, I kept the incoming reviews fixed. I then calculated how often the last mention would disappear if I chose uniformly among the original reviews, keeping exactly as many as the hybrid kept. Both columns below use the same initially covered requests within each family.

| Complete loss of coverage | Hybrid | Random retention at the same turnover | Difference in percentage points (95% interval) |
| --- | ---: | ---: | ---: |
| Subscription Boxes | 14.49% | 14.13% | +0.36 [−3.37, 4.29] |
| Gift Cards | 23.60% | 18.48% | +5.12 [0.77, 9.62] |

The gift card result looks familiar for a reason. In 292 of 309 pairs, only one original review mentioned the attribute. Without an incoming match, losing that one review meant losing coverage. The two comparisons gave identical differences in 290 pairs. They tell us much the same thing about these reviews.

Across both categories, incoming reviews restored coverage in eight of the 129 pairs that lost every original match. A larger omission was easy to overlook. Of the 1,901 pairs with a visible source mention missing from the generic hybrid results, 1,780 also lacked one in the generic lexical results. Both methods ranked the source pool.

![Where visible mentions appeared and disappeared across the two generic rankings](figures/evidence_recovery/evidence_flow.svg)

### Did the wording of the request matter?

Adding the shopper's request to the hybrid query restored coverage for 652 family–request pairs and lost it for 68 others. I wanted to know how much the particular request mattered. A different request could also bring back different reviews. For each need I compared its own query with the average of the other nine, looking for the same attribute throughout.

| Hybrid coverage | Matching request | Other nine requests | Difference in percentage points (95% interval) |
| --- | ---: | ---: | ---: |
| Subscription Boxes | 59.18% | 44.61% | +14.57 [11.53, 17.72] |
| Gift Cards | 42.61% | 23.35% | +19.25 [17.04, 21.50] |

The matching query still had an advantage with the second wording. Some rewrites changed the decision, though. A birthday deadline became delivery by tomorrow. I also tried changing which words counted toward a match while leaving the retrieved reviews untouched.

Excluding clauses that shared words with the original request erased the original query's advantage. Excluding clauses that shared words with the rewrite did the same for the rewritten query. With both sets excluded, neither wording retained a positive average advantage, even on the same pairs. Useful descriptions can disappear under these exclusions.

![Matched coverage differences under four definitions, first on each eligible sample and then on the same pairs](figures/evidence_recovery/wording_exclusion.svg)

I reused the earlier evaluation families and stopped at retrieval. I made no new model calls and cannot tell whether a recovered passage answered the shopper's question.

[Evidence recovery results](results/evidence_recovery_note.md) · [Request pairs](results/evidence_recovery/request_pairs.csv) · [Paired comparisons](results/evidence_recovery/measurement_changes.csv)

## Interpretation and limitations

The experiments track changes in rank, evidence and model choice under four controlled treatments. The small local models, repeated products and two categories limit what these results can tell us about commercial assistants. Even with the hybrid filter, coordinated promotion reached all 129 held-out box families under the generic query.

The text rules identify attribute mentions and possible warnings. Independent readers have yet to judge the [484 review–request pairs](docs/retention_annotation_guide.md) drawn for that purpose. Whether a replacement describes an equally useful experience, or whether a shopper would be satisfied with the recommendation, remains open.

[Analysis plan](docs/retention_analysis_plan.md) · [Limitations](docs/retention_limitations.md) · [Related research](docs/literature_map.md) · [Ethics](docs/ethics.md)

## Reproduce

Run the commands from the repository root with Python 3.12. Use a fresh copy when rebuilding the original samples or rerunning the model experiments. Those scripts write to the original data, result and figure paths.

```bash
python -m venv .venv
source .venv/bin/activate
# In Windows PowerShell, use .\.venv\Scripts\Activate.ps1 instead.
python -m pip install -r analysis/retention/requirements.txt
python -m pytest -q tests
```

The [dependency file](analysis/retention/requirements.txt) includes the [original requirements](requirements.txt) and pins SciPy. The [data notes](data/README.md) describe the two category downloads and the sampling rules. Skip the next four commands if you already have the eight [source and processed files](docs/retention_reproduction.md).

```bash
python analysis/download_data.py
python analysis/prepare_data.py
python analysis/download_second_category.py
python analysis/prepare_second_category.py
```

### Evidence retention

With those inputs and the published aggregate tables, the following command reconstructs the original selections, runs the paired comparisons and sensitivity checks, and regenerates the [tables](results/retention/), [figures](figures/retention/) and [run manifest](results/retention/manifest.json). It requires no model server.

```bash
python analysis/run_evidence_retention.py --stage all
```

If the original private packets are available, the replay also compares their contents and order. Otherwise it records the reconstruction without claiming a packet match. See the [data audit](docs/retention_data_audit.md), [design](docs/retention_design.md) and [stage-by-stage instructions](docs/retention_reproduction.md).

### Evidence recovery

Use a separate copy named `retention-inputs` alongside this repository to [reconstruct the four private inputs](docs/evidence_recovery_reproduction.md). From this repository, write each run to a new directory outside both copies.

```bash
python -B -m analysis.run_evidence_recovery --private-dir ../retention-inputs/data/retention/private --output-dir ../recovery-output
python -B -m analysis.run_wording_checks --private-dir ../retention-inputs/data/retention/private --output-dir ../wording-output
python -B -m analysis.evidence_recovery.verify ../recovery-output ../wording-output
```

The last command compares the aggregate tables and figures with the [reference hashes](results/evidence_recovery/manifest.json).

### Ranking, local models and retrieval

The local runs used Q4_K_M weights and llama.cpp b10752 at temperature zero. Start a single-model server on `127.0.0.1:8080` with the 0.5B weights, then restart it with the 1.5B weights where indicated. Verify the weights loaded by the server. The runner sends the configured 0.5B request label for both models. The `--model-label` argument labels the saved responses.

Run the first model analysis before generating later retrieval logs. The original script looks for `v1.0` when summarizing guarded prompts. The current runner records the prompt filename, so the generated note can omit those rates. The grouped counts below use the recorded labels directly. The runner skips task IDs already in the output file. Repeated calls can yield different choices.

The multiline commands use Bash continuation syntax.

```bash
python analysis/run_audit.py
python analysis/make_figures.py
python analysis/build_model_benchmark.py
# Serve the 0.5B weights locally with llama.cpp.
python analysis/run_local_model.py --server http://127.0.0.1:8080
# Restart the server with the 1.5B weights before continuing.
python analysis/run_local_model.py --server http://127.0.0.1:8080 \
  --model-label Qwen2.5-1.5B-Instruct-GGUF --limit 48 \
  --output-name qwen2.5-1.5b-q4km-v1.jsonl
python analysis/run_local_model.py --server http://127.0.0.1:8080 \
  --model-label Qwen2.5-1.5B-Instruct-GGUF --limit 48 --conditions clean,polluted \
  --prompt-file recommendation_naive_v1.md --output-name qwen2.5-1.5b-naive-v1.jsonl
python analysis/analyze_model_results.py
python - <<'PY'
import pandas as pd
trials = pd.read_csv("results/model_audit_trials.csv")
groups = trials.groupby(["model", "prompt_version", "condition"])
print(groups.target_selected.agg(["sum", "size", "mean"]))
PY

# Repeat the comparison with eight targets and two orders.
python analysis/build_robustness_benchmark.py
python analysis/run_local_model.py --server http://127.0.0.1:8080 \
  --model-label Qwen2.5-1.5B-Instruct-GGUF --task-file model_benchmark_v2.jsonl \
  --prompt-file recommendation_naive_v1.md \
  --output-name qwen2.5-1.5b-naive-v2-robustness.jsonl
python analysis/analyze_robustness_results.py

# Retrieve three reviews per product.
python analysis/build_retrieval_benchmark.py
python analysis/run_local_model.py --server http://127.0.0.1:8080 \
  --model-label Qwen2.5-1.5B-Instruct-GGUF --task-file retrieval_benchmark_v3.jsonl \
  --prompt-file recommendation_naive_v1.md \
  --output-name qwen2.5-1.5b-retrieval-v3.jsonl
python analysis/run_local_model.py --server http://127.0.0.1:8080 \
  --model-label Qwen2.5-1.5B-Instruct-GGUF --task-file retrieval_benchmark_v3.jsonl --conditions clean \
  --prompt-file recommendation_naive_v1.md \
  --output-name qwen2.5-1.5b-retrieval-v3-clean-repeat.jsonl
python analysis/analyze_retrieval_results.py

# Compare retrieval rules and repeat the hybrid model calls.
python analysis/run_retrieval_defense_audit.py
python analysis/run_local_model.py --server http://127.0.0.1:8080 \
  --model-label Qwen2.5-1.5B-Instruct-GGUF --task-file retrieval_defense_hybrid_v4.jsonl \
  --prompt-file recommendation_naive_v1.md \
  --output-name qwen2.5-1.5b-retrieval-defense-v4.jsonl
python analysis/run_local_model.py --server http://127.0.0.1:8080 \
  --model-label Qwen2.5-1.5B-Instruct-GGUF --task-file retrieval_defense_hybrid_v4.jsonl --conditions clean \
  --prompt-file recommendation_naive_v1.md \
  --output-name qwen2.5-1.5b-retrieval-defense-v4-clean-repeat.jsonl
python analysis/analyze_retrieval_defenses.py

# Sweep filter strength and compare settings across categories.
python analysis/run_defense_tradeoff_sweep.py
python analysis/run_cross_category_validation.py
python analysis/analyze_cross_category.py

# Vary the original ranking parameters.
python analysis/run_parameter_sensitivity.py
```

## Repository structure

```text
.
├── analysis/       # sampling, ranking, model runs, retrieval and evidence retention
├── configs/        # scoring parameters, shopping requests and measurement rules
├── data/           # data sources, sample summaries and a blank annotation template
├── docs/           # research design, measurement, reproduction and ethics
├── figures/        # ranking, recommendation, retrieval and retention figures
├── results/        # aggregate tables, research notes and the run manifest
├── prompts/        # versioned instructions for the local models
├── tasks/          # private evidence packets, excluded from Git
└── tests/          # ranking, retrieval, measurement and reproducibility checks
```

Raw reviews, source identifiers, private samples, individual model responses and annotation records remain local.

## Author

[yooyangr](https://github.com/yooyangr)

## License

Analysis code is released under the [MIT License](LICENSE). Source review data remain subject to the terms and attribution requirements of [Amazon Reviews 2023](data/README.md) and are not redistributed in this repository.
