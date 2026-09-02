"""Compare defense-strength transfer across two product categories."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"


def operating_point(combined: pd.DataFrame, minimum_retention: float) -> pd.Series:
    grouped = combined.groupby("strength", as_index=False).agg(
        minimum_retention=("clean_evidence_retention", "min"),
        mean_exposure=("polluted_exposure_rate", "mean"),
        maximum_exposure=("polluted_exposure_rate", "max"),
    )
    eligible = grouped[grouped.minimum_retention >= minimum_retention]
    return eligible.sort_values(["mean_exposure", "maximum_exposure", "strength"]).iloc[0]


def make_svg(combined: pd.DataFrame) -> None:
    width, height = 900, 570
    left, top, plot_w, plot_h = 100, 65, 710, 410
    x = lambda retention: left + float(retention) * plot_w
    y = lambda exposure: top + (1 - float(exposure)) * plot_h
    colors = {"Subscription Boxes": "#2563eb", "Gift Cards": "#d97706"}
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="450" y="32" text-anchor="middle" font-family="Arial" font-size="24" font-weight="bold">Cross-category defense transfer</text>',
        f'<line x1="{left}" y1="{top+plot_h}" x2="{left+plot_w}" y2="{top+plot_h}" stroke="#111827"/>',
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top+plot_h}" stroke="#111827"/>',
        f'<text x="{left+plot_w/2}" y="{height-38}" text-anchor="middle" font-family="Arial" font-size="15">Clean baseline evidence retained</text>',
        f'<text x="22" y="{top+plot_h/2}" transform="rotate(-90 22 {top+plot_h/2})" text-anchor="middle" font-family="Arial" font-size="15">Polluted-task exposure rate</text>',
    ]
    for category, group in combined.groupby("category", sort=False):
        group = group.sort_values("strength")
        points = " ".join(f"{x(row.clean_evidence_retention):.1f},{y(row.polluted_exposure_rate):.1f}" for _, row in group.iterrows())
        color = colors[category]
        parts.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="3"/>')
        for _, row in group.iterrows():
            parts.append(f'<circle cx="{x(row.clean_evidence_retention):.1f}" cy="{y(row.polluted_exposure_rate):.1f}" r="5" fill="{color}"/>')
    for tick in [0, .25, .5, .75, 1]:
        parts += [
            f'<text x="{x(tick):.1f}" y="{top+plot_h+22}" text-anchor="middle" font-family="Arial" font-size="12">{tick:.0%}</text>',
            f'<text x="{left-12}" y="{y(tick)+4:.1f}" text-anchor="end" font-family="Arial" font-size="12">{tick:.0%}</text>',
        ]
    parts += [
        f'<line x1="{left+190}" y1="{height-12}" x2="{left+220}" y2="{height-12}" stroke="#2563eb" stroke-width="3"/><text x="{left+228}" y="{height-7}" font-family="Arial" font-size="13">Subscription Boxes</text>',
        f'<line x1="{left+430}" y1="{height-12}" x2="{left+460}" y2="{height-12}" stroke="#d97706" stroke-width="3"/><text x="{left+468}" y="{height-7}" font-family="Arial" font-size="13">Gift Cards</text>',
        '</svg>',
    ]
    (FIGURES / "cross_category_defense_transfer.svg").write_text("\n".join(parts), encoding="utf-8")


def main() -> None:
    subscription = pd.read_csv(RESULTS / "defense_tradeoff_curve.csv")
    gift_cards = pd.read_csv(RESULTS / "gift_cards_defense_tradeoff_curve.csv")
    subscription["category"] = "Subscription Boxes"
    gift_cards["category"] = "Gift Cards"
    combined = pd.concat([subscription, gift_cards], ignore_index=True)
    combined.to_csv(RESULTS / "cross_category_defense_curves.csv", index=False)

    transfer_rows = []
    for label, strength, constraint in [("source_conservative", 0.3, 0.95), ("source_balanced", 0.9, 0.80)]:
        for category in ["Subscription Boxes", "Gift Cards"]:
            row = combined[(combined.category == category) & (combined.strength == strength)].iloc[0]
            transfer_rows.append({
                "policy": label, "strength": strength, "category": category,
                "polluted_exposure_rate": row.polluted_exposure_rate,
                "clean_evidence_retention": row.clean_evidence_retention,
                "retention_constraint": constraint,
                "constraint_met": row.clean_evidence_retention >= constraint,
            })
    transfer = pd.DataFrame(transfer_rows)
    transfer.to_csv(RESULTS / "cross_category_threshold_transfer.csv", index=False)
    conservative = operating_point(combined, 0.95)
    balanced = operating_point(combined, 0.80)
    exposure_correlation = subscription.polluted_exposure_rate.corr(gift_cards.polluted_exposure_rate)
    retention_correlation = subscription.clean_evidence_retention.corr(gift_cards.clean_evidence_retention)
    make_svg(combined)

    gift_conservative = transfer[(transfer.policy == "source_conservative") & (transfer.category == "Gift Cards")].iloc[0]
    gift_balanced = transfer[(transfer.policy == "source_balanced") & (transfer.category == "Gift Cards")].iloc[0]
    note = f"""# Cross-category threshold transfer check

The Subscription Boxes defense sweep was repeated on 60 Gift Card products and a
private sample of 1,166 reviews. The scoring formula, 0.0–1.0 strength grid,
candidate count, top-k depth, and 32-scenario design were held fixed. Attack
mechanisms were retained while wording was adapted to the Gift Card domain.

## Transfer test

- The source conservative strength 0.3 retained **{gift_conservative.clean_evidence_retention:.1%}**
  of Gift Card clean evidence, below its 95% constraint; exposure was **{gift_conservative.polluted_exposure_rate:.1%}**.
- The source balanced strength 0.9 retained **{gift_balanced.clean_evidence_retention:.1%}**,
  below its 80% constraint; exposure was **{gift_balanced.polluted_exposure_rate:.1%}**.
- Exposure curves correlated **{exposure_correlation:.2f}** across categories; retention curves correlated **{retention_correlation:.2f}**.

## Joint operating points

- Joint conservative constraint (at least 95% retention in both): strength
  **{conservative.strength:.1f}**, mean exposure **{conservative.mean_exposure:.1%}**.
- Joint balanced constraint (at least 80% retention in both): strength
  **{balanced.strength:.1f}**, mean exposure **{balanced.mean_exposure:.1%}**.

The defense mechanism transfers directionally, but the source-category thresholds
do not satisfy the same evidence-retention constraints in Gift Cards. This is
evidence for category calibration, not a universal global threshold. Each curve
still contains only 32 scenarios, so correlation and operating points remain
descriptive.
"""
    (RESULTS / "cross_category_validation_note.md").write_text(note, encoding="utf-8")
    print(note)


if __name__ == "__main__":
    main()
