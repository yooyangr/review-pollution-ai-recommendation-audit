# Reproducing the evidence retention analysis

Run from the repository root with Python 3.12. The tested environment used Python 3.12.4, pandas 2.2.2, NumPy 1.26.4, SciPy 1.13.1, Matplotlib 3.8.4 and pytest 7.4.4. The analysis reuses the original ranking, review generation and retrieval functions. The dependency file includes the repository requirements and pins SciPy. No model weights, inference server, credentials or additional categories are needed.

```bash
python -m venv .venv
source .venv/bin/activate
# In Windows PowerShell, use .\.venv\Scripts\Activate.ps1 instead.
python -m pip install -r analysis/retention/requirements.txt
```

## Inputs

Use [the original source and sampling instructions](../data/README.md). The pipeline reads the following files in the repository.

```text
data/raw/subscription_boxes_reviews.jsonl
data/raw/subscription_boxes_meta.jsonl
data/raw/gift_cards_reviews.jsonl
data/raw/gift_cards_meta.jsonl
data/processed/private_catalog.csv
data/processed/private_reviews.csv
data/processed/private_gift_cards_catalog.csv
data/processed/private_gift_cards_reviews.csv
tasks/retrieval_benchmark_v3.jsonl
tasks/retrieval_defense_hybrid_v4.jsonl
```

The first eight files are required. The final two allow exact packet checks. If missing, replication rebuilds them in memory and flags those checks as reconstruction only. Original aggregate tables, scripts and configuration files are already versioned. Private inputs are excluded. For a fresh copy without the private files, use the category downloaders and preparation commands in the data notes in a separate empty checkout, and bring the eight inputs to the paths above. Do not run historical writers in a checkout containing results you wish to keep. Compare [input hashes](../results/retention/audit_sources.csv) before a rerun. File line endings may differ by operating system.

## Run and check

```bash
python analysis/run_evidence_retention.py --stage all
python -m pytest -q -p no:cacheprovider tests
```

The default is all stages. To resume after an interruption, run the affected stage and its successors. Each file is replaced only after a complete temporary write. The run manifest is written last. Treat an interrupted collection of files as incomplete until validation succeeds. Keep any prior manual annotation round separately. The annotation stage checks existing sheets before rewriting them and leaves reader submissions alone.

```bash
python analysis/run_evidence_retention.py --stage audit
python analysis/run_evidence_retention.py --stage reconstruct
python analysis/run_evidence_retention.py --stage replicate
python analysis/run_evidence_retention.py --stage prepare
python analysis/run_evidence_retention.py --stage pilot
python analysis/run_evidence_retention.py --stage retrospective
python analysis/run_evidence_retention.py --stage experiment
python analysis/run_evidence_retention.py --stage analyze
python analysis/run_evidence_retention.py --stage robustness
python analysis/run_evidence_retention.py --stage annotations
python analysis/run_evidence_retention.py --stage figures
python analysis/run_evidence_retention.py --stage validate
```

The aggregate tables are in `results/retention/` and the figures are in `figures/retention/`. The [design record](../results/retention/design_freeze.json) lists the paths relative to the repository root. For each file, `original_sha256` records the bytes frozen before evaluation and `lf_sha256` records the normalized digest. The replay file also retains its digest before a trailing blank line was removed. After evaluation I integrated the files into the repository's existing directories, revised links and replaced shorthand labels with descriptions. The five affected entries retain their earlier digests and record a `current_lf_sha256` for the integrated version. Validation checks the current digest when present and the normalized one otherwise. No scoring rule, request, threshold or split changed.

The [run manifest](../results/retention/manifest.json) records executable code, settings, versions, input hashes, denominators and table checksums. The seed is 6323. To compare deterministic runs, save the manifest, run the full command again and compare the `outputs` maps. Execution dates can differ. Compare decompressed contents for private gzip files.

- The audit and reconstruction write the audit tables and ignored source links. Replication calls the historical functions without calling their file writers. The retrospective stage measures the frozen panels.
- Preparation builds the ignored review pools. The pilot uses development only. The experiment saves matching clause spans, per-condition results and hybrid review membership under `data/retention/private/`. The same row can contribute to the historical continuity and expanded analyses. Never combine those samples.
- Analysis writes [family means](../results/retention/policies.csv), [counts](../results/retention/pooled_counts.csv), [valid rows](../results/retention/valid_rows.csv), [uncertainty](../results/retention/uncertainty.csv), [selection](../results/retention/operating_points.csv) and supporting tables. In policy tables, n_ counts contributing families and rows_ counts valid presentations. Polluted counts include four attacks. Means are proportions unless columns count reviews or types. Strength zero and one are the lexical and hybrid endpoints. The request-specific policies change the query. For polluted random rows use the separate [random check](../results/retention/random_reference.csv).
- Robustness writes [sensitivity results](../results/retention/robustness.csv) and the unrelated control. Scenarios ending in matched give the corresponding original rule on common support. The additional diagnostic named no_shared_terms_except_stems exempts the request openings I, need and want. Full text uses 2,000 characters because the screen caps length there.
- The [blind sample](retention_annotation_guide.md) and reader submissions stay private. No ratings are required for any automated result. [Figures](retention_figures.md) are editable SVGs. Validation recomputes nine quantities for every held-out clean hybrid pair via a separate join of membership and clause records.

All 43 aggregate CSVs reproduce the values obtained before the files were moved. The five SVGs use a fixed salt for their internal drawing identifiers. The 45,990 numerical checks include undefined values. They test internal consistency. Independent readers would still have to assess the labels.
