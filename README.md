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
├── tasks/          # clean evidence packets for a future versioned LLM audit
└── tests/           # treatment and text-signal checks
```

## Interpretation boundary

The completed experiment audits a transparent review-based recommendation
baseline. It does not yet report vulnerability estimates for a named commercial
LLM. Such claims require frozen evidence packets, exact model/version records,
prompt-order controls, raw outputs, and repeated runs. `build_llm_packets.py`
prepares that extension without fabricating model results.

## Author

[yooyangr](https://github.com/yooyangr)

## License

Analysis code is released under the MIT License. Source review data remain subject
to the terms and attribution requirements of the Amazon Reviews 2023 research
dataset and are not redistributed in this repository.

