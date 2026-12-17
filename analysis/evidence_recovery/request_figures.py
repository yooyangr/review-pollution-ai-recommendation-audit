"""Request controls and exposure on fixed target labels. All estimates use source records."""
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
import numpy as np

from analysis.retention.label_evidence import requirements

CATEGORIES = (("subscription_boxes", "Subscription Boxes"), ("gift_cards", "Gift Cards"))
NAMES = dict(variety="Variety", repeat="Repeated items", arrival="Arrival time", packaging="Packaging",
             damage="Damage or loss", cancel="Cancellation", billing="Billing", value="Value", fit="Fit",
             gift="Gift suitability", online="Online use", store="In-store use", electronic="Email",
             physical="Physical card", timing="Timing", activation="Activation", restrictions="Restrictions",
             location="Location limits", ease="Ease of use", support="Support")
POLICIES = ("lexical", "hybrid")
WORDINGS = ("request", "paraphrase")
INK, GRAY, BLUE, ORANGE = "#1b2e40", "#4d6272", "#006898", "#b14b0b"
GRID = "#dce3e8"
ARMS = {"generic": ("Generic", GRAY, "^"), "matched": ("Matched", BLUE, "o"),
        "mismatched": ("Mean of nine alternatives", ORANGE, "s")}


def _header(height, title, subtitle):
    fig = plt.figure(figsize=(10.6, height), facecolor="white")
    fig.text(.03, 1 - .41/height, title, weight="bold", color=INK, fontsize=16)
    fig.text(.03, 1 - .72/height, subtitle, color=GRAY, fontsize=10)
    return fig


def _matrix(table, category, name):
    fig = _header(10.4, f"Request specificity in {name}",
                  "Rows give the shopping need being evaluated. Columns supply the numbered request to retrieval.")
    qs = list(requirements(category))
    frame = table[table.category == category]
    scale = LinearSegmentedColormap.from_list("mentions", ["#f4f8fb", "#a3cadb", "#31759a", "#103650"])
    for i, wording in enumerate(WORDINGS):
        for j, policy in enumerate(POLICIES):
            data = frame[(frame.policy == policy) & (frame.wording == wording)]
            matrix = data.pivot(index="target", columns="supplied", values="coverage").loc[qs, qs]
            sizes = data.groupby("target").pairs.first()
            x = .269 + j * .363
            y = .532 - i * .415
            ax = fig.add_axes([x, y, .34, .329])
            ax.pcolormesh(matrix.to_numpy(), vmin=0, vmax=1, cmap=scale,
                          edgecolors="white", linewidth=.7, rasterized=False)
            ax.invert_yaxis()
            ticks = np.arange(len(qs)) + .5
            ax.set_xticks(ticks, [str(k + 1) for k in range(len(qs))])
            ax.xaxis.tick_top()
            ax.tick_params(length=0, labelsize=9, colors=GRAY)
            ax.spines[:].set_visible(False)
            labels = [f"{k+1}.  {NAMES[q]}   ({int(sizes[q])})" for k, q in enumerate(qs)]
            ax.set_yticks(ticks, labels if j == 0 else [])
            form = "original wording" if wording == "request" else "paraphrase"
            ax.set_title(f"{policy.title()} retrieval, {form}", fontsize=11, weight="bold", color=INK, pad=10)
            for (row, col), rate in np.ndenumerate(matrix.values):
                if row == col:
                    ax.add_patch(Rectangle((col+.03, row+.03), .94, .94, fill=False, color=ORANGE, lw=1.6))
                label = f"{100 * rate:.0f}" if np.isfinite(rate) else "n/a"
                if 0 < rate < .005:
                    label = "<1"
                elif .995 <= rate < 1:
                    label = ">99"
                ax.text(col+.5, row+.5, label, ha="center", va="center",
                        fontsize=9, color="white" if rate > .62 else INK)
    fig.text(.03, .073, "Cells show coverage (%) in clean top-three results. Darker cells indicate higher coverage. "
             "Outlines mark matched requests.", color=INK, fontsize=9.2)
    fig.text(.03, .043, "Parentheses count eligible families with at least one visible source mention for the row. "
             "Each column uses the same families.", color=GRAY, fontsize=9)
    return fig


def _axis(fig, j, y, height, title, n, pairs, labels):
    ax = fig.add_axes([.237 + .383 * j, y, .285, height])
    ax.set_title(title, fontsize=11, weight="bold", color=INK, pad=18)
    ax.text(.5, 1.015, f"{int(n)} families, {int(pairs):,} pairs", transform=ax.transAxes,
            size=9, color=GRAY, ha="center")
    ax.spines[:].set_visible(False)
    ax.set_xlim(-.04, 1.04)
    ax.set_xticks(np.arange(5)/4, ["0%", "25%", "50%", "75%", "100%"])
    ax.set_ylim(len(labels)-.5, -.5)
    ax.set_yticks(np.arange(len(labels)), labels if j == 0 else [])
    ax.tick_params(length=0, labelsize=9.6, colors=GRAY, pad=6)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color=GRID, lw=.75)
    for level in range(len(labels) - 1):
        ax.axhline(level+.5, color=GRID, lw=.55)
    return ax


def _point(ax, y, rate, color, marker, lo=None, hi=None):
    if lo is not None and np.isfinite(lo) and np.isfinite(hi):
        ax.plot([lo, hi], [y, y], color=color, lw=1.65)
    if np.isfinite(rate):
        ax.plot(rate, y, marker, color=color, ms=6.8, markeredgewidth=.55, markeredgecolor="white")
    label = f"{rate:.1%}" if np.isfinite(rate) else "n/a"
    ax.text(1.23, y, label, transform=ax.get_yaxis_transform(), ha="right", va="center", color=color, fontsize=9)


def _legend(fig, series):
    handles = [Line2D([], [], color=c, marker=m, lw=0, label=label, markersize=7)
               for label, c, m in series]
    fig.legend(handles=handles, ncol=len(handles), loc="upper left", frameon=False, borderaxespad=0,
               bbox_to_anchor=(.019, 1-.855/fig.get_figheight()), labelcolor=INK, fontsize=10)


def _intervals(table, recovery=False):
    if recovery:
        fig = _header(8.8, "Which missing mentions return after a request?",
                      "Two fixed groups of family and shopping need pairs without a visible match in the generic hybrid packet.")
        panels = [("B", "Both methods missed", .549), ("C", "Lost after filtering", .14)]
        arms = ["matched", "mismatched"]
    else:
        fig = _header(6.35, "Coverage when the supplied request changes",
                      "Each request is evaluated against the same target need. All comparisons use three clean reviews.")
        panels = [(None, "", .204)]
        arms = list(ARMS)
    _legend(fig, [ARMS[arm] for arm in arms])
    ci = table.set_index(["category", "analysis", "contrast"])
    rows = [(policy, wording) for policy in POLICIES for wording in WORDINGS]
    labels = [p.title() + (", original" if w == "request" else ", paraphrase") for p, w in rows]
    for group, description, y in panels:
        for j, (category, name) in enumerate(CATEGORIES):
            prefix = "request_recovery" if recovery else "specificity"
            suffix = f"_{group}" if recovery else ""
            title = f"{name} · {description}" if recovery else name
            first = ci.loc[(category, prefix + "_lexical_request" + suffix, "matched"), :]
            ax = _axis(fig, j, y, .25 if recovery else .51, title, first.families, first.pairs, labels)
            for i, (policy, wording) in enumerate(rows):
                analysis = f"{prefix}_{policy}_{wording}{suffix}"
                for offset, arm in zip(np.linspace(-.25, .25, len(arms)), arms):
                    value = ci.loc[(category, analysis, arm), :]
                    _, color, marker = ARMS[arm]
                    _point(ax, i + offset, value.estimate, color, marker, value.lower, value.upper)
    note = ("Both methods missed an available mention, or lexical retrieval displayed one and the hybrid lost the last match."
            if recovery else "A need contributes only when its pool has a visible source mention. The generic packet is identical across wordings.")
    fig.text(.03, .078, note, color=INK, fontsize=9.1)
    fig.text(.03, .036, "Families receive equal weight. Lines show pointwise 95% bootstrap intervals where at least "
             "20 families contribute.", color=GRAY, fontsize=9)
    return fig


def _exposure(table):
    fig = _header(10.0, "Source coverage and exposure to injected reviews",
                  "Both rates use needs with a visible source mention. Each polluted condition adds five reviews.")
    legend = [("Clean coverage", GRAY, "^"), ("Coverage after injection", BLUE, "o"),
              ("Any injected review retrieved", ORANGE, "s")]
    _legend(fig, legend)
    data = table.set_index(["category", "policy", "wording", "attack", "arm"])
    queries = [("request", "generic"), ("request", "matched"), ("request", "mismatched"),
               ("paraphrase", "matched"), ("paraphrase", "mismatched")]
    labels = ["Generic", "Matched, original", "Other, original", "Matched, paraphrase", "Other, paraphrase"]
    for i, policy in enumerate(POLICIES):
        for j, (category, name) in enumerate(CATEGORIES):
            first = data.loc[(category, policy, "request", "pooled", "generic"), :]
            ax = _axis(fig, j, .538-.404*i, .27, f"{name} · {policy.title()}",
                       first.eligible_families, first.eligible_pairs, labels)
            for pos, (wording, arm) in enumerate(queries):
                clean = data.loc[(category, policy, wording, "clean", arm), :]
                pooled = data.loc[(category, policy, wording, "pooled", arm), :]
                rates = [clean.coverage, pooled.coverage, pooled.eligible_exposure]
                for offset, (_, color, marker), rate in zip((-.265, 0., .265), legend, rates):
                    _point(ax, pos + offset, rate, color, marker)
    fig.text(.03, .072, "The four attacks receive equal weight. Other requests average the nine alternatives "
             "for each need before family averaging.", fontsize=9, color=INK)
    fig.text(.03, .041, "Over all ten targets, matched and alternative exposure coincide by construction. "
             "Restricting to eligible needs breaks that balance.", fontsize=9, color=GRAY)
    return fig


def draw(tables, out):
    """Save new vector figures only. Existing output files are never replaced."""
    plots = [(f"request_matrix_{category}", _matrix, (tables["request_specificity_matrix"], category, name))
             for category, name in CATEGORIES]
    plots.extend([("request_coverage", _intervals, (tables["paired_uncertainty"],)),
                  ("request_recovery", _intervals, (tables["paired_uncertainty"], True)),
                  ("request_exposure", _exposure, (tables["manipulation_exposure"],))])
    with plt.rc_context({"font.family": "DejaVu Sans"}):
        for stem, make, inputs in plots:
            fig = make(*inputs)
            try:
                with (out / f"{stem}.svg").open("xb") as stream:
                    fig.savefig(stream, format="svg", metadata={"Date": None})
            finally:
                plt.close(fig)

