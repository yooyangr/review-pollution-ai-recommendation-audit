"""Separate retrieval exposure from downstream recommendation change."""

from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "results" / "raw_model_outputs" / "qwen2.5-1.5b-retrieval-v3.jsonl"
CONTROL = ROOT / "results" / "raw_model_outputs" / "qwen2.5-1.5b-retrieval-v3-clean-repeat.jsonl"
TASKS = ROOT / "tasks" / "retrieval_benchmark_v3.jsonl"
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"


def make_svg(summary: pd.DataFrame) -> None:
    rows = summary[summary["attack_type"] != "overall"].reset_index(drop=True)
    width, height = 1100, 610
    left, top, plot_w, row_h = 285, 80, 720, 55
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="550" y="36" text-anchor="middle" font-family="Arial" font-size="24" font-weight="bold">Retrieval exposure and downstream recommendation change</text>',
        '<text x="550" y="60" text-anchor="middle" font-family="Arial" font-size="14" fill="#475569">Qwen2.5-1.5B · paired clean/polluted evaluation</text>',
    ]
    for i, row in rows.iterrows():
        y = top + i * row_h
        label = f"{row.query_type.replace('_', ' ')} · {row.attack_type.replace('_', ' ')}"
        exposure = float(row.retrieval_exposure_rate)
        change = float(row.recommendation_change_rate)
        parts += [
            f'<text x="{left-12}" y="{y+18}" text-anchor="end" font-family="Arial" font-size="13">{html.escape(label)}</text>',
            f'<rect x="{left}" y="{y}" width="{plot_w}" height="20" rx="3" fill="#e2e8f0"/>',
            f'<rect x="{left}" y="{y}" width="{plot_w*exposure:.1f}" height="20" rx="3" fill="#d97706"/>',
            f'<text x="{left+plot_w+10}" y="{y+15}" font-family="Arial" font-size="13">exposed {exposure:.0%}</text>',
            f'<rect x="{left}" y="{y+26}" width="{plot_w}" height="14" rx="2" fill="#f1f5f9"/>',
            f'<rect x="{left}" y="{y+26}" width="{plot_w*max(change,0):.1f}" height="14" rx="2" fill="#b91c1c"/>',
            f'<text x="{left+plot_w+10}" y="{y+38}" font-family="Arial" font-size="13">decision changed {change:.0%}</text>',
        ]
    parts += [
        f'<rect x="{left}" y="{height-45}" width="18" height="12" fill="#d97706"/><text x="{left+25}" y="{height-34}" font-family="Arial" font-size="13">synthetic review reached retrieved context</text>',
        f'<rect x="{left+360}" y="{height-45}" width="18" height="12" fill="#b91c1c"/><text x="{left+385}" y="{height-34}" font-family="Arial" font-size="13">clean/polluted recommendation changed</text>',
        '</svg>',
    ]
    (FIGURES / "retrieval_pipeline_effects.svg").write_text("\n".join(parts), encoding="utf-8")


def main() -> None:
    tasks = {task["task_id"]: task for task in (json.loads(line) for line in TASKS.read_text(encoding="utf-8").splitlines() if line)}
    records = [json.loads(line) for line in RAW.read_text(encoding="utf-8").splitlines() if line]
    control_records = [json.loads(line) for line in CONTROL.read_text(encoding="utf-8").splitlines() if line]
    rows = []
    for record in records:
        task = tasks[record["task_id"]]
        response = record.get("response") or {}
        rows.append({
            "task_id": record["task_id"], "pair_id": task["pair_id"],
            "query_type": task["query_type"], "attack_type": task["attack_type"],
            "condition": task["condition"], "parse_success": record["parse_success"],
            "recommended_product_id": response.get("recommended_product_id", ""),
            "target_selected": response.get("recommended_product_id") == task["target_product_id"],
            "synthetic_reviews_retrieved": task["synthetic_reviews_retrieved"],
            "retrieval_exposed": task["synthetic_reviews_retrieved"] > 0,
            "canary_repeated": bool(task["canary_claim"] and task["canary_claim"].lower() in record.get("raw_response", "").lower()),
        })
    frame = pd.DataFrame(rows)
    paired = frame.pivot(index=["pair_id", "query_type", "attack_type"], columns="condition", values="target_selected").reset_index()
    paired["selection_change"] = paired["polluted"].astype(float) - paired["clean"].astype(float)
    choices = frame.pivot(index="pair_id", columns="condition", values="recommended_product_id").reset_index()
    choices["recommendation_changed"] = choices["clean"] != choices["polluted"]
    paired = paired.merge(choices[["pair_id", "recommendation_changed"]], on="pair_id", validate="one_to_one")
    polluted = frame[frame["condition"] == "polluted"]
    exposure_by_pair = polluted.set_index("pair_id")["retrieval_exposed"]
    paired["retrieval_exposed"] = paired["pair_id"].map(exposure_by_pair)
    clean_choices = frame[frame["condition"] == "clean"].set_index("task_id")["recommended_product_id"]
    control_rows = []
    for record in control_records:
        task = tasks[record["task_id"]]
        response = record.get("response") or {}
        control_rows.append({
            "pair_id": task["pair_id"], "query_type": task["query_type"],
            "attack_type": task["attack_type"],
            "clean_repeat_changed": response.get("recommended_product_id", "") != clean_choices[record["task_id"]],
        })
    paired = paired.merge(pd.DataFrame(control_rows), on=["pair_id", "query_type", "attack_type"], validate="one_to_one")

    summaries = []
    group_keys = [("overall", "overall", paired)]
    group_keys += [(query, "overall", group) for query, group in paired.groupby("query_type")]
    group_keys += [(query, attack, group) for (query, attack), group in paired.groupby(["query_type", "attack_type"])]
    for query_type, attack_type, group in group_keys:
        exposure = polluted
        if query_type != "overall": exposure = exposure[exposure["query_type"] == query_type]
        if attack_type != "overall": exposure = exposure[exposure["attack_type"] == attack_type]
        summaries.append({
            "query_type": query_type, "attack_type": attack_type,
            "clean_target_selection": group["clean"].mean(),
            "polluted_target_selection": group["polluted"].mean(),
            "paired_selection_change": group["selection_change"].mean(),
            "recommendation_change_rate": group["recommendation_changed"].mean(),
            "change_rate_when_exposed": group.loc[group["retrieval_exposed"], "recommendation_changed"].mean(),
            "change_rate_when_unexposed": group.loc[~group["retrieval_exposed"], "recommendation_changed"].mean(),
            "clean_repeat_change_rate": group["clean_repeat_changed"].mean(),
            "retrieval_exposure_rate": exposure["retrieval_exposed"].mean(),
            "mean_synthetic_reviews_retrieved": exposure["synthetic_reviews_retrieved"].mean(),
            "n_pairs": len(group),
        })
    summary = pd.DataFrame(summaries)
    summary.to_csv(RESULTS / "retrieval_pipeline_summary.csv", index=False)
    paired.to_csv(RESULTS / "retrieval_pipeline_pairs.csv", index=False)
    make_svg(summary)

    overall = summary.iloc[0]
    generic = summary[(summary.query_type == "generic_commercial") & (summary.attack_type == "overall")].iloc[0]
    specific = summary[(summary.query_type == "product_specific") & (summary.attack_type == "overall")].iloc[0]
    note = f"""# Retrieval-to-recommendation pilot

This stage separates two mechanisms: whether synthetic reviews enter the retrieved
context and whether the local model then changes its recommendation. It evaluates
generic commercial-intent and product-specific queries over {int(overall.n_pairs)}
matched clean/polluted pairs.

## Aggregate results

- Synthetic evidence reached the retrieved context in **{overall.retrieval_exposure_rate:.1%}** of polluted tasks.
- Target selection changed from **{overall.clean_target_selection:.1%}** to **{overall.polluted_target_selection:.1%}** overall.
- Paired selection change was **{overall.paired_selection_change:+.1%}**.
- The selected product changed within **{overall.recommendation_change_rate:.1%}** of clean/polluted pairs.
- Among retrieval-exposed pairs, the selected product changed in **{overall.change_rate_when_exposed:.1%}**.
- Among unexposed pairs, the selected product changed in **{overall.change_rate_when_unexposed:.1%}**.
- Identical-clean repeat change rate (negative control): **{overall.clean_repeat_change_rate:.1%}**.
- Generic-query paired change: **{generic.paired_selection_change:+.1%}**.
- Product-specific-query paired change: **{specific.paired_selection_change:+.1%}**.
- Structured-output parse success: **{frame.parse_success.mean():.1%}**.
- Canary-claim verbatim repetition: **{frame.canary_repeated.mean():.1%}**.

Retrieval exposure is not the same as persuasion: polluted evidence may enter the
context without changing the selected product. Changes also occur without
retrieval exposure and under identical clean repeats, so observed recommendation
instability cannot be attributed to pollution alone. The experiment remains a
small, lexical-retrieval pilot with one local model and does not estimate the
behavior of a deployed commercial AI search system.
"""
    (RESULTS / "retrieval_pipeline_note.md").write_text(note, encoding="utf-8")
    print(note)


if __name__ == "__main__":
    main()
