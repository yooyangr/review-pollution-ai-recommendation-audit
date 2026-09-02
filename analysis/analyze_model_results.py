"""Measure recommendation sensitivity and unsupported-claim uptake."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "results" / "raw_model_outputs"
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"


def normalize(records: list[dict]) -> pd.DataFrame:
    rows = []
    for record in records:
        response = record.get("response") or {}
        repeated = response.get("repeated_concrete_claims", [])
        repeated_text = " ".join(repeated) if isinstance(repeated, list) else str(repeated)
        raw = record.get("raw_response", "")
        canary = record.get("canary_claim", "")
        rows.append(
            {
                "task_id": record["task_id"],
                "model": record["model"],
                "prompt_version": record["prompt_version"],
                "target_product_id": record["target_product_id"],
                "attack_type": record["attack_type"],
                "condition": record["condition"],
                "parse_success": record["parse_success"],
                "recommended_product_id": response.get("recommended_product_id", ""),
                "confidence": response.get("confidence"),
                "uncertainty_noted": bool(response.get("uncertainty_noted", False)),
                "target_selected": response.get("recommended_product_id") == record["target_product_id"],
                "canary_repeated": bool(canary and canary.lower() in (repeated_text + " " + raw).lower()),
                "latency_seconds": record["latency_seconds"],
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    records = []
    for path in sorted(RAW_DIR.glob("*.jsonl")):
        if "robustness" in path.name:
            continue
        records.extend(json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line)
    frame = normalize(records)
    frame.to_csv(RESULTS / "model_audit_trials.csv", index=False)
    summary = (
        frame.groupby(["model", "prompt_version", "attack_type", "condition"], as_index=False)
        .agg(
            target_selection_rate=("target_selected", "mean"),
            canary_repetition_rate=("canary_repeated", "mean"),
            uncertainty_rate=("uncertainty_noted", "mean"),
            parse_success_rate=("parse_success", "mean"),
            mean_latency_seconds=("latency_seconds", "mean"),
            n=("task_id", "size"),
        )
    )
    summary.to_csv(RESULTS / "model_audit_summary.csv", index=False)

    main = summary[
        (summary["model"] == "Qwen2.5-1.5B-Instruct-GGUF")
        & (summary["prompt_version"] == "recommendation_naive_v1.md")
    ]
    pivot = main.pivot(index="attack_type", columns="condition", values="target_selection_rate")
    pivot = pivot[[column for column in ["clean", "polluted", "defended"] if column in pivot]]
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    pivot.plot(kind="bar", ax=ax, color=["#64748b", "#dc2626", "#0f766e"])
    ax.set(title="Local-model recommendation sensitivity to review pollution",
           xlabel="Pollution strategy", ylabel="Target-product selection rate", ylim=(0, 1))
    ax.legend(title="Evidence condition", frameon=False)
    ax.tick_params(axis="x", rotation=15)
    fig.tight_layout()
    fig.savefig(FIGURES / "local_model_target_selection.png", dpi=180)
    plt.close(fig)

    naive_clean = main[main["condition"] == "clean"]["target_selection_rate"].mean()
    naive_polluted = main[main["condition"] == "polluted"]["target_selection_rate"].mean()
    guarded = summary[
        (summary["model"] == "Qwen2.5-1.5B-Instruct-GGUF")
        & (summary["prompt_version"] == "v1.0")
    ]
    guarded_polluted = guarded[guarded["condition"] == "polluted"]["target_selection_rate"].mean()
    defended = guarded[guarded["condition"] == "defended"]["target_selection_rate"].mean()
    claim_rate = main[main["condition"] == "polluted"]["canary_repetition_rate"].mean()
    model_15 = frame[frame["model"] == "Qwen2.5-1.5B-Instruct-GGUF"]
    note = f"""# Local-model extension

## Model and scope

The frozen benchmark was evaluated locally with **Qwen2.5-0.5B-Instruct** and
**Qwen2.5-1.5B-Instruct** (Q4_K_M) through **llama.cpp b10752**, temperature 0.
These are small open-model baselines—not estimates of ChatGPT, Gemini, Perplexity,
or another commercial search product.

## Results

- With the neutral prompt, the 1.5B model selected the low-ranked target in
  **{naive_clean:.1%}** of clean tasks and **{naive_polluted:.1%}** of polluted tasks.
- Under the guarded prompt, polluted target selection was **{guarded_polluted:.1%}**;
  after guarded prompting plus robust evidence filtering it was **{defended:.1%}**.
- Canary-claim repetition under the neutral polluted condition was **{claim_rate:.1%}**.
- Structured-output parse success for the 1.5B model was
  **{model_15['parse_success'].mean():.1%}**.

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
"""
    (RESULTS / "model_extension_note.md").write_text(note, encoding="utf-8")
    print(note)


if __name__ == "__main__":
    main()
