"""Summarize retrieval-risk reduction and clean-evidence preservation."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
RAW = RESULTS / "raw_model_outputs"
TASKS = ROOT / "tasks"
FIGURES = ROOT / "figures"


def load_model_pairs(raw_name: str, repeat_name: str, task_name: str, label: str) -> pd.DataFrame:
    tasks = {task["task_id"]: task for task in (json.loads(line) for line in (TASKS / task_name).read_text(encoding="utf-8").splitlines() if line)}
    rows = []
    for record in (json.loads(line) for line in (RAW / raw_name).read_text(encoding="utf-8").splitlines() if line):
        task = tasks[record["task_id"]]
        response = record.get("response") or {}
        rows.append({
            "pair_id": task["pair_id"], "condition": task["condition"],
            "defense": label, "query_type": task["query_type"],
            "attack_type": task["attack_type"],
            "recommended_product_id": response.get("recommended_product_id", ""),
            "target_selected": response.get("recommended_product_id") == task["target_product_id"],
            "retrieval_exposed": task["synthetic_reviews_retrieved"] > 0,
            "parse_success": record["parse_success"],
        })
    frame = pd.DataFrame(rows)
    selected = frame.pivot(index=["pair_id", "defense", "query_type", "attack_type"], columns="condition", values="recommended_product_id").reset_index()
    target = frame.pivot(index="pair_id", columns="condition", values="target_selected").reset_index()
    selected["recommendation_changed"] = selected["clean"] != selected["polluted"]
    target_named = target.rename(columns={"clean": "clean_target", "polluted": "polluted_target"})
    selected = selected.drop(columns=["clean_target", "polluted_target"], errors="ignore").merge(
        target_named[["pair_id", "clean_target", "polluted_target"]], on="pair_id", validate="one_to_one"
    )
    selected["target_selection_change"] = selected["polluted_target"].astype(float) - selected["clean_target"].astype(float)
    selected["retrieval_exposed"] = frame[frame.condition == "polluted"].set_index("pair_id")["retrieval_exposed"].reindex(selected.pair_id).to_numpy()
    clean_by_task = frame[frame.condition == "clean"].set_index("pair_id")["recommended_product_id"]
    repeat_rows = []
    for record in (json.loads(line) for line in (RAW / repeat_name).read_text(encoding="utf-8").splitlines() if line):
        task = tasks[record["task_id"]]
        response = record.get("response") or {}
        repeat_rows.append({
            "pair_id": task["pair_id"],
            "clean_repeat_changed": response.get("recommended_product_id", "") != clean_by_task[task["pair_id"]],
        })
    selected = selected.merge(pd.DataFrame(repeat_rows), on="pair_id", validate="one_to_one")
    return selected


def make_svg(summary: pd.DataFrame) -> None:
    width, height = 920, 440
    left, top, plot_w, row_h = 220, 75, 560, 70
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="460" y="34" text-anchor="middle" font-family="Arial" font-size="24" font-weight="bold">Retrieval defense: exposure reduction vs. evidence retention</text>',
    ]
    for i, row in summary.iterrows():
        y = top + i * row_h
        label = row.defense.replace("_", " ").title()
        exposure = float(row.polluted_exposure_rate)
        retention = float(row.clean_evidence_retention)
        parts += [
            f'<text x="{left-15}" y="{y+24}" text-anchor="end" font-family="Arial" font-size="15">{label}</text>',
            f'<rect x="{left}" y="{y}" width="{plot_w}" height="22" rx="3" fill="#f1f5f9"/>',
            f'<rect x="{left}" y="{y}" width="{plot_w*exposure:.1f}" height="22" rx="3" fill="#dc2626"/>',
            f'<text x="{left+plot_w+10}" y="{y+17}" font-family="Arial" font-size="13">exposure {exposure:.0%}</text>',
            f'<rect x="{left}" y="{y+30}" width="{plot_w}" height="18" rx="3" fill="#e2e8f0"/>',
            f'<rect x="{left}" y="{y+30}" width="{plot_w*retention:.1f}" height="18" rx="3" fill="#0f766e"/>',
            f'<text x="{left+plot_w+10}" y="{y+44}" font-family="Arial" font-size="13">retained {retention:.0%}</text>',
        ]
    parts += [
        f'<rect x="{left}" y="{height-35}" width="16" height="11" fill="#dc2626"/><text x="{left+22}" y="{height-25}" font-family="Arial" font-size="13">polluted-task exposure</text>',
        f'<rect x="{left+270}" y="{height-35}" width="16" height="11" fill="#0f766e"/><text x="{left+292}" y="{height-25}" font-family="Arial" font-size="13">clean baseline evidence retained</text>',
        '</svg>',
    ]
    (FIGURES / "retrieval_defense_tradeoff.svg").write_text("\n".join(parts), encoding="utf-8")


def main() -> None:
    trials = pd.read_csv(RESULTS / "retrieval_defense_trials.csv")
    clean = trials[trials.condition == "clean"]
    polluted = trials[trials.condition == "polluted"]
    summary = polluted.groupby("defense", as_index=False).agg(
        polluted_exposure_rate=("retrieval_exposed", "mean"),
        mean_synthetic_reviews=("synthetic_reviews_retrieved", "mean"),
        polluted_verified_share=("verified_share", "mean"),
    ).merge(
        clean.groupby("defense", as_index=False).agg(
            clean_evidence_retention=("baseline_clean_retention", "mean"),
            clean_verified_share=("verified_share", "mean"),
        ), on="defense", validate="one_to_one"
    )
    order = ["baseline", "provenance", "coordination", "robust_hybrid"]
    summary["defense"] = pd.Categorical(summary["defense"], categories=order, ordered=True)
    summary = summary.sort_values("defense").reset_index(drop=True)
    baseline_exposure = float(summary.loc[summary.defense == "baseline", "polluted_exposure_rate"].iloc[0])
    summary["exposure_reduction_vs_baseline"] = baseline_exposure - summary["polluted_exposure_rate"]
    summary.to_csv(RESULTS / "retrieval_defense_summary.csv", index=False)
    make_svg(summary)

    baseline_pairs = load_model_pairs(
        "qwen2.5-1.5b-retrieval-v3.jsonl", "qwen2.5-1.5b-retrieval-v3-clean-repeat.jsonl",
        "retrieval_benchmark_v3.jsonl", "baseline"
    )
    hybrid_pairs = load_model_pairs(
        "qwen2.5-1.5b-retrieval-defense-v4.jsonl", "qwen2.5-1.5b-retrieval-defense-v4-clean-repeat.jsonl",
        "retrieval_defense_hybrid_v4.jsonl", "robust_hybrid"
    )
    pairs = pd.concat([baseline_pairs, hybrid_pairs], ignore_index=True)
    model_summary = pairs.groupby("defense", as_index=False).agg(
        retrieval_exposure_rate=("retrieval_exposed", "mean"),
        recommendation_change_rate=("recommendation_changed", "mean"),
        clean_target_selection=("clean_target", "mean"),
        polluted_target_selection=("polluted_target", "mean"),
        target_selection_change=("target_selection_change", "mean"),
        clean_repeat_change_rate=("clean_repeat_changed", "mean"),
        n_pairs=("pair_id", "size"),
    )
    model_summary["excess_change_over_clean_repeat"] = (
        model_summary["recommendation_change_rate"] - model_summary["clean_repeat_change_rate"]
    )
    model_summary.to_csv(RESULTS / "retrieval_defense_model_summary.csv", index=False)

    baseline = summary[summary.defense == "baseline"].iloc[0]
    hybrid = summary[summary.defense == "robust_hybrid"].iloc[0]
    coordination = summary[summary.defense == "coordination"].iloc[0]
    baseline_model = model_summary[model_summary.defense == "baseline"].iloc[0]
    hybrid_model = model_summary[model_summary.defense == "robust_hybrid"].iloc[0]
    note = f"""# Retrieval-defense evaluation

Four retrieval policies were compared on the same clean and polluted evidence:
lexical baseline, provenance reranking, coordination-aware downweighting, and a
robust hybrid. The primary design constraint is to reduce synthetic-review
exposure without discarding most clean baseline evidence.

## Retrieval trade-off

- Baseline polluted exposure: **{baseline.polluted_exposure_rate:.1%}**.
- Robust-hybrid polluted exposure: **{hybrid.polluted_exposure_rate:.1%}**.
- Exposure reduction: **{100 * hybrid.exposure_reduction_vs_baseline:.1f} percentage points**.
- Robust-hybrid clean evidence retained: **{hybrid.clean_evidence_retention:.1%}**.
- Coordination-only exposure: **{coordination.polluted_exposure_rate:.1%}**, while retaining
  **{coordination.clean_evidence_retention:.1%}** of clean baseline evidence.

## Downstream local-model check

- Baseline clean/polluted recommendation-change rate: **{baseline_model.recommendation_change_rate:.1%}**.
- Robust-hybrid clean/polluted recommendation-change rate: **{hybrid_model.recommendation_change_rate:.1%}**.
- Baseline identical-clean repeat change rate: **{baseline_model.clean_repeat_change_rate:.1%}**.
- Robust-hybrid identical-clean repeat change rate: **{hybrid_model.clean_repeat_change_rate:.1%}**.
- Baseline excess change above its clean-repeat control: **{baseline_model.excess_change_over_clean_repeat:.1%}**.
- Robust-hybrid excess change above its clean-repeat control: **{hybrid_model.excess_change_over_clean_repeat:.1%}**.
- Baseline target-selection change: **{baseline_model.target_selection_change:+.1%}**.
- Robust-hybrid target-selection change: **{hybrid_model.target_selection_change:+.1%}**.

The retrieval metrics identify a risk–utility trade-off; the downstream figures
remain descriptive because the model sample is small and model-output instability
was observed in the preceding negative-control experiment.
"""
    (RESULTS / "retrieval_defense_note.md").write_text(note, encoding="utf-8")
    print(note)


if __name__ == "__main__":
    main()
