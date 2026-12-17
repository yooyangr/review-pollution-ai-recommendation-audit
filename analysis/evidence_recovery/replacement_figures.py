"""Display complete-loss rates at equal turnover on a common probability scale."""

from math import ceil

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np


CATEGORIES = (("subscription_boxes", "Subscription Boxes"), ("gift_cards", "Gift Cards"))
INK = "#1b2e40"
MUTED = "#4d6272"
COLORS = {"A": "#006898", "B": "#b14b0b", "C": MUTED, "D": MUTED}
MARKERS = {"A": "o", "B": "s", "C": "D", "D": "^"}


def _figure(title, subtitle):
    fig = plt.figure(figsize=(10.4, 5.4), facecolor="white")
    fig.text(.03, .91, title, fontsize=16, weight="bold", color=INK)
    fig.text(.03, .85, subtitle, fontsize=10, color=MUTED)
    return fig


def _axis(fig, index, ceiling, title):
    ax = fig.add_axes([.29 + .36 * index, .265, .258, .46])
    step = 5 if ceiling <= 25 else 10 if ceiling <= 50 else 20
    ticks = np.arange(0, ceiling + 1, step)
    ax.set_xticks(ticks, [f"{v}%" for v in ticks])
    ax.set_xlim(-.025 * ceiling, 1.025 * ceiling)
    ax.set_ylim(0, 1)
    ax.set_yticks([])
    ax.tick_params(axis="x", colors=MUTED, length=0, pad=4, labelsize=9)
    ax.spines[:].set_visible(False)
    ax.grid(axis="x", color="#dce3e8", linewidth=.8)
    ax.set_axisbelow(True)
    ax.set_title(title, size=11, color=INK, weight="bold", pad=17)
    return ax


def _ceiling(peak):
    step = .05 if peak <= .25 else .1 if peak <= .5 else .2
    return min(100, max(10, round(100 * step * ceil(peak / step))))


def _point(ax, arm, y, estimate, lower=np.nan, upper=np.nan):
    if np.isfinite(lower) and np.isfinite(upper):
        ax.plot([100 * lower, 100 * upper], [y, y], color=COLORS[arm], lw=1.4)
    if np.isfinite(estimate):
        ax.plot(100 * estimate, y, marker=MARKERS[arm], ms=6.5, color=COLORS[arm],
                markeredgewidth=.5, markeredgecolor="white", zorder=4)
    ax.text(1.24, y, f"{estimate:.1%}" if np.isfinite(estimate) else "n/a",
            transform=ax.transAxes, va="center", ha="right", fontsize=9.5, color=COLORS[arm])


def _conditions(overall, uncertainty):
    fig = _figure("Loss of the last visible mention at equal turnover",
                  "Among requests with a lexical match, how often does the final packet contain no match?")
    summary = overall.set_index("category")
    ci = uncertainty[uncertainty.analysis == "matched_replacement"].set_index(["category", "contrast"])
    bounds = ci[ci.index.get_level_values("contrast").isin(list("ABCD"))].upper
    ceiling = _ceiling(np.nanmax([*bounds, *summary[list("ABCD")].values.ravel()]))
    labels = ["Observed hybrid", "Random retention", "Random additions", "Both random"]
    for idx, (key, title) in enumerate(CATEGORIES):
        ax = _axis(fig, idx, ceiling, title)
        row = summary.loc[key]
        ax.text(.5, 1.02, f"{int(row.families)} families, {int(row.pairs)} pairs",
                transform=ax.transAxes, ha="center", size=9, color=MUTED)
        for j, arm in enumerate("ABCD"):
            y = .875 - j / 4
            interval = ci.loc[(key, arm), :]
            _point(ax, arm, y, row[arm], interval.lower, interval.upper)
            if idx == 0:
                fig.text(.03, .265 + .46 * y, arm, size=10, color=COLORS[arm],
                         weight="bold", va="center")
                fig.text(.064, .265 + .46 * y, labels[j], size=10, color=INK, va="center")
        diff = ci.loc[(key, "A_minus_B"), :]
        label = f"A − B   {100 * diff.estimate:+.1f} pp"
        if np.isfinite(diff.lower) and np.isfinite(diff.upper):
            label += f"   [{100 * diff.lower:+.1f}, {100 * diff.upper:+.1f}]"
        fig.text(.426 + idx * .36, .155, label, ha="center", color=INK, fontsize=9.5, weight="bold")
    fig.text(.03, .087, "B keeps the observed additions. C keeps the observed originals. "
             "Each comparison fixes the number replaced.", size=9, color=MUTED)
    fig.text(.03, .038, "Equal family weights. Lines and brackets show pointwise 95% family bootstrap intervals. "
             "Differences are in percentage points.", size=8.6, color=MUTED)
    return fig


def _scarcity(frame):
    fig = _figure("Complete loss by the number of matching source reviews",
                  "Each group counts matches in the full eligible pool. All pairs had a visible match in the lexical top three.")
    data = frame[frame.stratum == "pool_matches"].copy()
    data["level"] = data.level.astype(str)
    rates = data.set_index(["category", "level"])
    ceiling = _ceiling(np.nanmax(rates[["A", "B"]].values))
    for idx, (key, title) in enumerate(CATEGORIES):
        ax = _axis(fig, idx, ceiling, title)
        for j, level in enumerate(["1", "2", "3+"]):
            y = (2.5 - j) / 3
            row = rates.loc[(key, level), :]
            if idx == 0:
                fig.text(.03, .265 + .46 * y, {"1": "1 matching review", "2": "2 matching reviews",
                         "3+": "3 or more matches"}[level], color=INK, fontsize=10, va="center")
            ax.text(.5, y + .09, f"{int(row.families)} families, {int(row.pairs)} pairs",
                    transform=ax.transAxes, ha="center", color=MUTED,
                    size=8.5, bbox=dict(facecolor="white", edgecolor="none", pad=0))
            _point(ax, "A", y + .01, row.A)
            _point(ax, "B", y - .08, row.B)
    handles = [Line2D([], [], marker=MARKERS[arm], color=COLORS[arm], lw=0, ms=7,
                      label=label) for arm, label in [
                          ("A", "Observed hybrid"), ("B", "Random retention with observed additions")]]
    fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(.016, .093),
               ncol=2, frameon=False, labelcolor=INK, fontsize=10, handletextpad=.3)
    fig.text(.03, .039, "Family-weighted loss at 420 characters per review. "
             "The same family can contribute different requests to several groups.", fontsize=9, color=MUTED)
    return fig


def draw(tables, out):
    """Create vector figures exclusively in the supplied external output directory."""
    with plt.rc_context({"font.family": "DejaVu Sans"}):
        for stem, factory, inputs in [
            ("matched_replacement", _conditions, ["matched_replacement", "paired_uncertainty"]),
            ("replacement_by_scarcity", _scarcity, ["replacement_by_scarcity"]),
        ]:
            fig = factory(*(tables[name] for name in inputs))
            try:
                with (out / f"{stem}.svg").open("xb") as stream:
                    fig.savefig(stream, format="svg", metadata={"Date": None})
            finally:
                plt.close(fig)
