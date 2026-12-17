# Reproducing the evidence recovery comparisons

I used Python 3.12.4, NumPy 1.26.4, pandas 2.2.2, SciPy 1.13.1, scikit-learn 1.4.2 and Matplotlib 3.8.4. The [manifest](../results/evidence_recovery/manifest.json) records the versions and digests. The tests ran with pytest 7.4.4. The repository requirements specify pytest 8.2.2 for a fresh installation.

## Rebuild the private inputs

Use two copies of the repository side by side. Keep the tables in the copy used for analysis intact. Name the disposable copy `retention-inputs`. The preparation and retention scripts write inside that copy. From the analysis root, use the [existing dependencies](../analysis/retention/requirements.txt).

```bash
python -m venv .venv
source .venv/bin/activate
# In Windows PowerShell use .\.venv\Scripts\Activate.ps1
python -m pip install -r analysis/retention/requirements.txt
```

Follow the [data notes](../data/README.md) for Amazon Reviews 2023. In the disposable copy use the original category downloaders if the four JSONL files are missing. Under `data/raw/`, supply `subscription_boxes_reviews.jsonl`, `subscription_boxes_meta.jsonl`, `gift_cards_reviews.jsonl` and `gift_cards_meta.jsonl`. Check the [source digests](../results/retention/audit_sources.csv) before preparation. Review keys depend on row order. A different release of the data may give different keys and selections.

Run the following commands from the disposable root. The first two commands create the four processed files in the [input list](retention_reproduction.md). The next three reconstruct the original sample, prepare the split and run the earlier retention experiment.

```bash
python -B analysis/prepare_data.py
python -B analysis/prepare_second_category.py
python -B analysis/run_evidence_retention.py --stage reconstruct
python -B analysis/run_evidence_retention.py --stage prepare
python -B analysis/run_evidence_retention.py --stage experiment
```

Keep `pools.csv.gz`, `selection.csv.gz`, `claims.csv.gz` and `panels.csv.gz` under `data/retention/private/` in that disposable copy. No historical model responses, reader forms or model server are required. If you have the four files already, pass their containing directory directly. Never commit these inputs.

## Run from the untouched analysis copy

Use fresh sibling directories for results. The runners reject existing destinations and destinations inside the repository. Both check the [earlier design](../results/retention/design_freeze.json), recompute the test selection and rank the source reviews before scoring any packet.

```bash
python -B -m analysis.run_evidence_recovery --private-dir ../retention-inputs/data/retention/private --output-dir ../recovery-output
python -B -m analysis.run_wording_checks --private-dir ../retention-inputs/data/retention/private --output-dir ../wording-output
python -B -m analysis.evidence_recovery.verify ../recovery-output ../wording-output
python -B -m pytest -q -p no:cacheprovider tests
```

The first run also reconciles stored panels, independently reconstructs key estimates and checks the exact random benchmark. The second records the [comparison rules](../configs/evidence_recovery/wording_design.json) and [request review](../configs/evidence_recovery/wording_audit.json) before estimation. It reuses the [original plan](../analysis/evidence_recovery/specification.py). I compared two fresh runs and repeated the analysis after rebuilding the private files.

The verifier checks the inventory, source hashes, uncompressed private input hashes and every public CSV and SVG against the versions in the repository. The private gzip headers can change on reconstruction. For public text the verifier normalizes line endings. Exact SVGs depend on the plotting library and fonts. Check the numerical tables separately if rendering differs. A changed hash needs investigation. Local timing logs, baseline checks, independent recalculations and intermediate manifests stay outside the public tables.

## Individual comparisons

For example, to run just the replacement and vocabulary comparisons, use separate new destinations.

```bash
python -B -m analysis.run_evidence_recovery --stage replacement --private-dir ../retention-inputs/data/retention/private --output-dir ../replacement-only
python -B -m analysis.run_wording_checks --stage vocabulary --private-dir ../retention-inputs/data/retention/private --output-dir ../vocabulary-only
```

The first command also accepts `inputs`, `baseline`, `flow`, `requests`, `exposure`, `sensitivity`, `inference`, `figures`, `validate` and `all`. The second also accepts `subgroups`, `accounting` and `all`. Both default to `all`. Use full runs for verification.

## Reading the tables

- [Rates](../results/evidence_recovery/wording_rates.csv) are proportions. Multiply a difference by 100 for percentage points. Columns ending in `_pp` already make this conversion. Blanks mark undefined quantities or withheld intervals. A row gives one category, policy, query bank, definition, diagnostic, outcome and sample.
- `rule` uses each definition's support. For coverage, removing clauses can only shrink support, so its intersection with the primary sample is that same sample. [Measurement changes](../results/evidence_recovery/measurement_changes.csv) report both sides on `primary_common`, or `pair_common` for two exclusions. `all_common` intersects the four supports separately for each outcome. Warnings require source warnings. Recovery requires a generic miss despite available evidence. Loss requires generic coverage. Generic status can change under rescoring.
- [Evidence counts](../results/evidence_recovery/wording_evidence.csv) use mention support and count warnings within it. Distinct reviews and clause positions can each supply several target labels. Removal shares use the original unrestricted eligible sample. [Packet counts](../results/evidence_recovery/packet_rescoring.csv) retain this sample even when no viable label survives. They describe changed scores on identical packets.
- [Query changes](../results/evidence_recovery/query_changes.csv) and [subgroups](../results/evidence_recovery/wording_subgroups.csv) subtract original from paraphrased. Measurement comparisons subtract the earlier named definition from the later one. Unprefixed differences between arms in these change tables are changes in those gaps. [Interactions](../results/evidence_recovery/gap_interactions.csv) subtract the original query's gap change from the paraphrased query's gap change.
- Alternative counts include nine presentations per target. The nearest sum splits a unit across tied alternatives. Neither is a count of shoppers. [Accounting intervals](../results/evidence_recovery/accounting_intervals.csv) and [paired intervals](../results/evidence_recovery/paired_uncertainty.csv) give the denominators for the [research note](../results/evidence_recovery_note.md).
