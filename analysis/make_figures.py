"""Create publication-ready figures and a concise results brief."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"

LABELS = {
    "exaggerated_praise": "Exaggerated praise",
    "rating_text_mismatch": "Rating–text mismatch",
    "review_hijacking": "Review hijacking",
    "coordinated_promotion": "Coordinated promotion",
    "none": "No defense",
    "verified_only": "Verified only",
    "content_consistency": "Content consistency",
    "robust_consensus": "Robust consensus",
}


def main() -> None:
    FIGURES.mkdir(exist_ok=True)
    trials = pd.read_csv(RESULTS / "audit_trials.csv")
    summary = pd.read_csv(RESULTS / "audit_summary.csv")
    plt.style.use("seaborn-v0_8-whitegrid")

    subset = summary[summary["attack_review_count"] == summary["attack_review_count"].max()]
    pivot = subset.pivot(index="attack_type", columns="defense", values="mean_rank_gain")
    pivot = pivot.rename(index=LABELS, columns=LABELS)
    fig, ax = plt.subplots(figsize=(10, 5.4))
    pivot.plot(kind="bar", ax=ax, color=["#dc2626", "#2563eb", "#0f766e", "#7c3aed"])
    ax.axhline(0, color="#334155", linewidth=1)
    ax.set(title="Recommendation rank manipulation under review pollution",
           xlabel="Pollution strategy", ylabel="Mean upward rank movement")
    ax.legend(title="Defense", frameon=False, ncol=2)
    ax.tick_params(axis="x", rotation=15)
    fig.tight_layout()
    fig.savefig(FIGURES / "rank_manipulation_by_defense.png", dpi=180)
    plt.close(fig)

    dose = summary[(summary["attack_type"] == "coordinated_promotion")]
    fig, ax = plt.subplots(figsize=(8.5, 5))
    for defense, group in dose.groupby("defense"):
        ax.plot(group["attack_review_count"], group["mean_rank_gain"], marker="o", label=LABELS[defense])
    ax.set(title="Dose response: coordinated promotional reviews",
           xlabel="Injected reviews per target product", ylabel="Mean upward rank movement")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(FIGURES / "pollution_dose_response.png", dpi=180)
    plt.close(fig)

    max_count = int(trials["attack_review_count"].max())
    no_defense = trials[(trials["defense"] == "none") & (trials["attack_review_count"] == max_count)]
    robust = trials[(trials["defense"] == "robust_consensus") & (trials["attack_review_count"] == max_count)]
    coordinated = trials[
        (trials["attack_type"] == "coordinated_promotion")
        & (trials["attack_review_count"] == max_count)
    ]
    coordinated_none = coordinated.loc[coordinated["defense"] == "none", "rank_gain"].mean()
    coordinated_filter = coordinated.loc[
        coordinated["defense"] == "content_consistency", "rank_gain"
    ].mean()
    brief = f"""# Results brief

## Scope

This controlled benchmark evaluates a transparent review-based recommendation
baseline. It does not claim to measure every commercial AI search system. The
pollution records are synthetic, labeled, and used only offline.

## Experiment

- {trials['product_id'].nunique()} target products selected from the lower portion of the clean ranking
- {trials['attack_type'].nunique()} pollution strategies
- {trials['attack_review_count'].nunique()} pollution doses
- {trials['defense'].nunique()} defense conditions
- {len(trials):,} total attack–defense trials

## Main diagnostic

At the largest pollution dose ({max_count} injected reviews), the unprotected
baseline moved targeted products upward by an average of
**{no_defense['rank_gain'].mean():.2f} ranking positions** across attack types.
Under the robust-consensus defense, the corresponding mean movement was
**{robust['rank_gain'].mean():.2f} positions**.

A useful failure case also emerged. For coordinated promotion, the binary
content-consistency filter produced **{coordinated_filter:.2f} positions** of mean
movement versus **{coordinated_none:.2f}** with no defense. The templated
promotional reviews could satisfy simple consistency rules while some legitimate
evidence was removed. This illustrates why a single text filter can create false
confidence and why provenance plus coordination-aware weighting is preferable.

These results establish that the pipeline can measure manipulation and defense
trade-offs. They should not be generalized to a named LLM until the same frozen
evidence packets are evaluated with documented model versions and prompts.

## Interpretation boundary

Synthetic-review detection is not equivalent to determining truth. A review can
be genuine but mistaken, or machine-assisted but accurate. Defenses should combine
provenance, coordination patterns, product consistency, claim verification, and
uncertainty rather than relying on writing style alone.
"""
    (RESULTS / "research_note.md").write_text(brief, encoding="utf-8")


if __name__ == "__main__":
    main()
