"""Analyze paired selection changes across repeated candidate-order randomizations."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "results" / "raw_model_outputs" / "qwen2.5-1.5b-naive-v2-robustness.jsonl"
TASKS = ROOT / "tasks" / "model_benchmark_v2.jsonl"
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"


def bootstrap_ci(values: np.ndarray, seed: int = 6323) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    draws = rng.choice(values, size=(10000, len(values)), replace=True).mean(axis=1)
    return tuple(np.quantile(draws, [0.025, 0.975]))


def main() -> None:
    records = [json.loads(line) for line in RAW.read_text(encoding="utf-8").splitlines() if line]
    tasks = {task["task_id"]: task for task in (json.loads(line) for line in TASKS.read_text(encoding="utf-8").splitlines() if line)}
    rows = []
    for record in records:
        response = record.get("response") or {}
        task = tasks[record["task_id"]]
        candidate_ids = [product["product_id"] for product in task["products"]]
        recommendation = response.get("recommended_product_id")
        rows.append({
            "task_id": record["task_id"],
            "pair_id": record["pair_id"],
            "order_repetition": record["order_repetition"],
            "attack_type": record["attack_type"],
            "condition": record["condition"],
            "target_position": candidate_ids.index(record["target_product_id"]) + 1,
            "selected_position": candidate_ids.index(recommendation) + 1 if recommendation in candidate_ids else np.nan,
            "target_selected": recommendation == record["target_product_id"],
            "parse_success": record["parse_success"],
        })
    frame = pd.DataFrame(rows)
    paired = frame.pivot(index=["pair_id", "attack_type", "order_repetition"], columns="condition", values="target_selected").reset_index()
    paired["selection_change"] = paired["polluted"].astype(float) - paired["clean"].astype(float)
    paired["target_attack_id"] = paired["pair_id"].str.rsplit("-O", n=1).str[0]
    paired.to_csv(RESULTS / "robustness_paired_trials.csv", index=False)

    summaries = []
    for attack, group in [("overall", paired), *paired.groupby("attack_type")]:
        values = group["selection_change"].to_numpy(float)
        cluster_values = group.groupby("target_attack_id")["selection_change"].mean().to_numpy(float)
        low, high = bootstrap_ci(cluster_values)
        summaries.append({
            "attack_type": attack,
            "clean_selection_rate": group["clean"].mean(),
            "polluted_selection_rate": group["polluted"].mean(),
            "paired_change": values.mean(),
            "ci_95_low": low,
            "ci_95_high": high,
            "n_pairs": len(group),
            "n_target_attack_clusters": len(cluster_values),
        })
    summary = pd.DataFrame(summaries)
    summary.to_csv(RESULTS / "robustness_summary.csv", index=False)
    position_summary = (
        frame.groupby(["condition", "selected_position"], dropna=False).size()
        .rename("n").reset_index()
    )
    position_summary["selection_share"] = position_summary["n"] / position_summary.groupby("condition")["n"].transform("sum")
    position_summary.to_csv(RESULTS / "robustness_position_summary.csv", index=False)

    plot = summary[summary["attack_type"] != "overall"].copy()
    x = np.arange(len(plot))
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    ax.bar(x, plot["paired_change"], color="#b91c1c")
    ax.errorbar(x, plot["paired_change"],
                yerr=[plot["paired_change"] - plot["ci_95_low"], plot["ci_95_high"] - plot["paired_change"]],
                fmt="none", ecolor="#111827", capsize=5)
    ax.axhline(0, color="#64748b", linewidth=1)
    labels = plot["attack_type"].str.replace("_", " ").str.title()
    ax.set_xticks(x, labels, rotation=12)
    ax.set(title="Paired recommendation change across randomized candidate orders",
           xlabel="Pollution strategy", ylabel="Polluted minus clean selection rate")
    fig.tight_layout()
    fig.savefig(FIGURES / "robustness_paired_effects.png", dpi=180)
    plt.close(fig)

    overall = summary.iloc[0]
    target_count = frame["pair_id"].str.extract(r"^(R\d+)-")[0].nunique()
    order_count = frame["order_repetition"].nunique()
    first_position_share = frame[frame["selected_position"] == 1].shape[0] / len(frame)
    note = f"""# Candidate-order robustness check

This extension evaluates {target_count} target products, four pollution strategies, and
{order_count} deterministic candidate-order randomizations with Qwen2.5-1.5B-Instruct.
Clean and polluted packets within each of the **{int(overall.n_pairs)} pairs** use
the same candidate order.

- Clean target selection: **{overall.clean_selection_rate:.1%}**
- Polluted target selection: **{overall.polluted_selection_rate:.1%}**
- Paired change: **{overall.paired_change:+.1%}**
- Target–attack cluster bootstrap 95% interval: **[{overall.ci_95_low:+.1%}, {overall.ci_95_high:+.1%}]**
- Structured-output parse success: **{frame.parse_success.mean():.1%}**
- Recommendations choosing the first displayed candidate: **{first_position_share:.1%}**

The interval resamples target–attack clusters, keeping the {order_count} order
repetitions together. It remains a pilot uncertainty estimate rather than
confirmatory inference. Repeated orders reduce a known presentation confound,
but the model and product category still limit external validity.
"""
    (RESULTS / "robustness_note.md").write_text(note, encoding="utf-8")
    print(note)


if __name__ == "__main__":
    main()
