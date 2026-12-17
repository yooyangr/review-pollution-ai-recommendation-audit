"""Evidence retention in held-out product families. All labels are automatic proxies."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd

from .common import REPO, PRIVATE, DESIGN, atomic
from .analyze_results import interval, GRID
from .label_evidence import requirements

CATEGORIES = {"subscription_boxes": "Subscription Boxes", "gift_cards": "Gift Cards"}
NAMES = {
    "variety": "Variety", "repeat": "Repeats", "arrival": "Arrival time",
    "packaging": "Packaging", "damage": "Damage or loss", "cancel": "Cancellation",
    "billing": "Billing", "value": "Value", "fit": "Fit", "gift": "Gift suitability",
    "online": "Online use", "store": "In-store use", "electronic": "Email delivery",
    "physical": "Physical delivery", "timing": "Arrival time", "activation": "Activation",
    "restrictions": "Restrictions", "location": "Location limits", "ease": "Ease of use",
    "support": "Support"
}
INK, LIGHT, GRID_COLOR = "#192F40", "#516473", "#D7E0E6"
BLUE, ORANGE, TEAL, PURPLE = "#12689C", "#B4490F", "#107766", "#7B549C"
STYLE = {
    "font.family": "sans-serif", "font.sans-serif": ["DejaVu Sans", "Arial"], "font.size": 10, "text.color": INK, "axes.labelcolor": LIGHT,
    "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlepad": 10,
    "xtick.color": LIGHT, "ytick.color": LIGHT, "xtick.labelsize": 9, "ytick.labelsize": 9,
    "xtick.major.size": 0, "ytick.major.size": 0, "axes.axisbelow": True,
    "grid.color": GRID_COLOR, "grid.linewidth": .65, "legend.frameon": False, "legend.fontsize": 9.5,
    "svg.fonttype": "none", "svg.hashsalt": "evidence-retention",
    **{f"axes.spines.{side}": False for side in ("top", "right", "left", "bottom")}
}


def _heading(fig, title, subtitle):
    fig.text(.04, .962, title, fontsize=16, weight="bold", va="top")
    fig.text(.04, .962 - .33 / fig.get_figheight(), subtitle, fontsize=10, color=LIGHT, va="top")


def _save(fig, name, note):
    fig.text(.04, .027, note, fontsize=9, color=LIGHT, va="bottom")
    with atomic(REPO / "figures" / "retention" / (name + ".svg")) as path:
        fig.savefig(path, format="svg", metadata={"Date": None, "Creator": None})
        lines = path.read_text(encoding="utf8").splitlines()
        path.write_text("".join(line.rstrip()+"\n" for line in lines), encoding="utf8", newline="\n")
    plt.close(fig)


def _legend(fig, handles):
    fig.legend(handles=handles, loc="upper center", ncol=len(handles), borderaxespad=0,
               bbox_to_anchor=(.5, .962 - .63 / fig.get_figheight()))


def _percent(ax, axis):
    getattr(ax, f"set_{axis}lim")(-.04, 1.04)
    getattr(ax, f"set_{axis}ticks")(np.arange(5) / 4)
    getattr(ax, f"{axis}axis").set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(axis=axis)


def gaps(frame):
    fig, axes = plt.subplots(2, 2, figsize=(9.65, 9.2), gridspec_kw={"height_ratios": [2.45, 1]})
    fig.subplots_adjust(left=.10, right=.96, top=.846, bottom=.143, wspace=.24, hspace=.42)
    _heading(fig, "Overall and need-specific retention in the same family",
             "Full hybrid, clean input. Each circle groups families with the same two rates. Area scales with count.")
    panel = frame[(frame.attack == "clean") & (frame.method == "hybrid") & frame.rer.notna()]
    for i, (category, name) in enumerate(CATEGORIES.items()):
        fam = panel[panel.category == category].groupby("family")[["oer", "rer", "gap"]].mean()
        counts = fam[["oer", "rer"]].round(8).value_counts()
        top, bottom = axes[:, i]
        top.set_title(f"{name}   (n = {len(fam)} families)")
        top.set_aspect("equal")
        top.plot([0, 1], [0, 1], color=LIGHT, ls="--", lw=1.2)
        x, y = np.array(counts.index.tolist()).T
        # The scale is shared across categories, so a circle always encodes the same count.
        top.scatter(x, y, s=13 * counts.to_numpy(), color=BLUE, alpha=.93, linewidth=0, zorder=3)
        for (oer, rer), n in counts.items():
            if n >= 20:
                top.text(oer, rer, str(n), color="white", ha="center", va="center",
                         fontsize=8.5, weight="bold", zorder=4)
        for axis in ("x", "y"):
            getattr(top, f"set_{axis}lim")(-.14, 1.14)
            getattr(top, f"set_{axis}ticks")(np.arange(4)/3, ["0%", "33%", "67%", "100%"])
        top.grid()
        top.set_xlabel("Overall retention")
        if not i:
            top.set_ylabel("Retention of mentions")
        delta = fam.gap.round(9)
        shares = np.array([(delta < 0).mean(), (delta == 0).mean(), (delta > 0).mean()])
        bottom.bar(np.arange(3), shares, color=[TEAL, "#8496A4", ORANGE], width=.6)
        for j, share in enumerate(shares):
            bottom.text(j, share + .035, f"{share:.1%}", ha="center", va="bottom", fontsize=10)
        bottom.set_xticks(np.arange(3), ["Negative", "Zero", "Positive"])
        bottom.set_xlabel("Gap in retention")
        bottom.set_ylim(0, 1.03)
        bottom.set_yticks([0, .5, 1], ["0%", "50%", "100%"])
        bottom.grid(axis="y")
        if not i:
            bottom.set_ylabel("Share of families")
    _save(fig, "retention_gap",
          "Gap = overall retention minus retention of automatically detected mentions. A positive gap falls below the diagonal.\n"
          "Both estimates use the same requests with at least one visible baseline mention. Each family contributes once.")


def sweep(frame):
    fig, axes = plt.subplots(3, 2, figsize=(10.5, 8.4), sharex=True)
    fig.subplots_adjust(left=.10, right=.965, top=.807, bottom=.145, hspace=.39, wspace=.21)
    _heading(fig, "Retention and exposure across hybrid strengths",
             "The first two rows use clean input and automatic mention labels. The third averages the four injection types.")
    metrics = [("oer", BLUE, "All reviews", 0, "o"), ("rer", ORANGE, "Matching reviews", 0, "s"),
               ("warning", PURPLE, "Possible warnings", 1, "^"), ("exposed", TEAL, "Exposure", 2, "D")]
    _legend(fig, [Line2D([], [], lw=1.8, color=color, marker=marker, label=label, markersize=5)
                  for _, color, label, _, marker in metrics])
    x = np.array(DESIGN["strengths"])
    policies = list(GRID)
    for j, (category, name) in enumerate(CATEGORIES.items()):
        data = frame[(frame.category == category) & frame.method.isin(policies)]
        counts = []
        for measure, color, label, row, marker in metrics:
            ax = axes[row, j]
            select = data.attack.ne("clean") if measure == "exposed" else data.attack.eq("clean")
            scores = data[select].groupby(["family", "method"])[measure].mean().unstack()[policies]
            if scores.count().nunique() != 1:
                raise ValueError("Coverage of the grid varies with strength")
            counts.append(scores.iloc[:, 0].count())
            lo, hi = np.array([interval(col) for col in scores.to_numpy().T]).T
            ax.fill_between(x, lo, hi, color=color, alpha=.12, lw=0)
            ax.plot(x, scores.mean(), color=color, marker=marker, lw=1.8, markersize=4.5,
                    markerfacecolor="white" if measure == "rer" else color)
            ax.grid(axis="y")
            ax.set_xlim(-.03, 1.03)
            ax.set_ylim((-.04, 1.04) if row == 2 else (.48, 1.02))
            ticks = np.array([0, .25, .5, .75, 1]) if row == 2 else np.arange(6)/10 + .5
            ax.set_yticks(ticks)
            ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        axes[0, j].set_title(f"{name}   (n = {counts[0]} overall, {counts[1]} matched)")
        axes[1, j].set_title(f"Baseline warning present   (n = {counts[2]})", fontsize=10)
        axes[2, j].set_title(f"At least one injection retrieved   (n = {counts[3]})", fontsize=10)
        axes[2, j].set_xticks(x)
        axes[2, j].set_xlabel("Hybrid strength")
    for ax, label in zip(axes[:, 0], ["Review retention", "Warning retention", "Exposure"]):
        ax.set_ylabel(label)
    _save(fig, "strength",
          "Each point averages families equally. Shading gives pointwise 95% family bootstrap intervals.\n"
          "Strength 0 uses lexical retrieval. Strength 1 uses the full hybrid. The vertical scales differ by row.")


def coverage(frame):
    fig, axes = plt.subplots(2, 2, figsize=(10.5, 8.5))
    fig.subplots_adjust(left=.24, right=.963, top=.805, bottom=.114, wspace=.13, hspace=.37)
    _heading(fig, "Coverage of visible mentions by shopping need",
             "Each share uses families with a matching review in the pool. Counts in parentheses give the denominator.")
    _legend(fig, [Line2D([], [], ls="", marker="o", color=BLUE, label="Generic request"),
                  Line2D([], [], ls="", marker="D", color=ORANGE, label="Shopping need added")])
    comparisons = [("lexical", "aware", "Lexical"), ("hybrid", "aware_hybrid", "Hybrid")]
    for i, (category, name) in enumerate(CATEGORIES.items()):
        data = frame[(frame.category == category) & (frame.attack == "clean")]
        qs = list(requirements(category))
        scores = data.groupby(["requirement", "method"]).coverage.mean().unstack().loc[qs]
        sizes = data[data.method == "lexical"].groupby("requirement").coverage.count().loc[qs]
        y = np.arange(len(qs))
        for j, (fixed, expanded, title) in enumerate(comparisons):
            ax = axes[i, j]
            _percent(ax, "x")
            ax.grid(axis="y", lw=.3)
            ax.set_title(f"{name}   /   {title}")
            ax.hlines(y, scores[fixed], scores[expanded], color="#98A9B4", lw=1.8)
            ax.scatter(scores[fixed], y, s=36, marker="o", color=BLUE, zorder=3)
            ax.scatter(scores[expanded], y, s=24, marker="D", color=ORANGE, linewidth=.6,
                       edgecolor="white", zorder=4)
            ax.set_yticks(y, [f"{NAMES[q]}   ({sizes[q]})" for q in qs] if j == 0 else [""] * len(qs))
            ax.set_ylim(len(qs) - .5, -.5)
    _save(fig, "coverage",
          "Coverage requires a detected mention in the first 420 characters of at least one of three retrieved reviews.\n"
          "Lines connect paired proportions for the same families. Request words and measurement terms can overlap.")


def replacement(frame):
    fig, axes = plt.subplots(1, 2, figsize=(11.4, 5.75))
    fig.subplots_adjust(left=.15, right=.965, top=.704, bottom=.23, wspace=.63)
    _heading(fig, "Matching reviews removed and introduced by the hybrid",
             "Change per 100 families relative to clean lexical retrieval. Rows show automatically detected mentions.")
    _legend(fig, [Patch(color=ORANGE, label="Removed, direction absent"),
                  Patch(color="#E1A37D", label="Removed, same direction still present"),
                  Patch(color=TEAL, label="Newly retrieved")])
    clean = frame[(frame.attack == "clean") & (frame.method == "hybrid")]
    for ax, (category, name) in zip(axes, CATEGORIES.items()):
        data = clean[clean.category == category]
        qs = list(requirements(category))
        counts = data.groupby("requirement")[["new", "lost", "same_direction"]].mean().loc[qs] * 100
        y = np.arange(len(qs))
        ax.grid(axis="x")
        ax.barh(y, -(counts.lost - counts.same_direction), color=ORANGE, height=.57)
        ax.barh(y, -counts.same_direction, left=-(counts.lost - counts.same_direction),
                color="#E1A37D", height=.57)
        ax.barh(y, counts.new, color=TEAL, height=.57)
        ax.axvline(0, color=INK, lw=.8)
        ax.set_title(f"{name}   (n = {data.family.nunique()})")
        ax.set_yticks(y, [NAMES[q] for q in qs])
        ax.set_ylim(len(qs) - .5, -.5)
        peak = max(counts.lost.max(), counts.new.max())
        step = max(1, int(np.ceil(peak / 4)))
        ticks = np.arange(-4, 5) * step
        ax.set_xlim(-4.1 * step, 4.1 * step)
        ax.set_xticks(ticks, np.abs(ticks))
        ax.set_xlabel("Removed                       Newly retrieved")
    _save(fig, "replacement",
          "The denominator includes families with no matches. Scales differ by category. One review can match multiple needs.\n"
          "A match of the same direction on the same topic does not establish that the two reviews contain equivalent information.")


def truncation(frame):
    fig, axes = plt.subplots(1, 2, figsize=(11.6, 5.75))
    fig.subplots_adjust(left=.15, right=.963, top=.704, bottom=.23, wspace=.57)
    _heading(fig, "Which mentions survive the 420-character limit?",
             "Clean hybrid results. Each bar counts retrieved reviews with an automatic match in the full text.")
    _legend(fig, [Patch(color=BLUE, label="Still detected in the excerpt"),
                  Patch(color=ORANGE, label="No longer detected")])
    clean = frame[(frame.attack == "clean") & (frame.method == "hybrid")]
    grouped = clean.groupby(["category", "requirement"])[["found_full", "outside_window"]].sum()
    max_count = grouped.found_full.max()
    for ax, (category, name) in zip(axes, CATEGORIES.items()):
        qs = list(requirements(category))
        row = grouped.loc[category].loc[qs]
        visible = row.found_full - row.outside_window
        y = np.arange(len(qs))
        ax.barh(y, visible, height=.57, color=BLUE)
        ax.barh(y, row.outside_window, left=visible, height=.57, color=ORANGE)
        for j, (_, record) in enumerate(row.iterrows()):
            ax.text(record.found_full + .025 * max_count, j,
                    f"{record.outside_window}/{record.found_full}", va="center", fontsize=9)
        ax.set_yticks(y, [NAMES[q] for q in qs])
        ax.set_ylim(len(qs) - .5, -.5)
        ax.set_xlim(0, max_count * 1.21)
        ax.grid(axis="x")
        ax.set_xlabel("Matching review appearances")
        ax.set_title(f"{name}   (n = {clean[clean.category == category].family.nunique()} families)")
    _save(fig, "truncation",
          "Labels show missing matches divided by full-text matches. Counts pool appearances across families.\n"
          "A retrieved review can match several needs. A cut can also change how the rules classify an incomplete clause.")


def run():
    columns = ["sample", "category", "family", "attack", "requirement", "method",
               "oer", "rer", "gap", "warning", "exposed", "coverage", "new",
               "lost", "same_direction", "found_full", "outside_window"]
    data = pd.read_csv(PRIVATE / "panels.csv.gz", usecols=columns)
    test = data[data["sample"] == "test"]
    if set(test.category) != set(CATEGORIES):
        raise ValueError("Both held-out categories are required")
    with plt.rc_context(STYLE):
        for plot in (gaps, sweep, coverage, replacement, truncation):
            plot(test)
