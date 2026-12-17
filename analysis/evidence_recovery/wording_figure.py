"""Show how the target definition changes the matched coverage gap."""
from pathlib import Path
import numpy as np


def draw(rates, folder):
    import matplotlib as mpl
    mpl.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from .request_figures import INK, GRAY, BLUE, ORANGE, GRID, CATEGORIES, _header
    from .wording import RULES, GAP

    selected = rates.query("diagnostic == 'standard' and outcome == 'coverage' and policy == 'hybrid'")
    limit = 10 * np.ceil(max(selected[GAP+"_upper"].max(), -selected[GAP+"_lower"].min())*10)
    with mpl.rc_context({"svg.hashsalt": "wording", "svg.fonttype": "none",
                         "font.family": "DejaVu Sans", "axes.unicode_minus": False}):
        fig = _header(7.55, "Which words count toward a match?",
                      "Hybrid coverage with the matching query minus the mean for nine alternatives, in percentage points")
        styles = [("request", "Original queries", BLUE, "o"), ("paraphrase", "Paraphrased queries", ORANGE, "s")]
        fig.legend([Line2D([], [], color=c, marker=m) for _, _, c, m in styles],
                   [s for _, s, _, _ in styles], loc="upper left", bbox_to_anchor=(.02, .894),
                   frameon=False, ncol=2, fontsize=10, labelcolor=INK)
        for j, (cat, name) in enumerate(CATEGORIES):
            for i, scope in enumerate(("rule", "all_common")):
                rows = selected[(selected.category == cat) & (selected.support == scope)]
                block = rows.set_index(["wording", "condition"])
                ns = [int(block.loc[("request", r), "pairs"]) for r in RULES]
                ax = fig.add_axes([.223 + j*.396, .557 - i*.36, .31, .232])
                title = "Eligible under each rule" if not i else "Same pairs under every rule"
                ax.set_title(name + "\n" + title, fontsize=10.5, color=INK, pad=10)
                ax.set_xlim(-limit, limit)
                ax.set_ylim(3.5, -.5)
                ax.set_xticks(np.arange(-limit, limit+1, 10))
                ax.axvline(0, color=GRAY, lw=1.1)
                ax.grid(axis="x", color=GRID, lw=.7)
                for k in range(3):
                    ax.axhline(k+.5, color=GRID, lw=.65)
                ax.spines[:].set_visible(False)
                names = ["No exclusion", "Original words", "Paraphrase words", "Either set"]
                ax.set_yticks(range(4), names if not j else [""]*4)
                ax.tick_params(length=0, labelsize=9.5, colors=GRAY, pad=5)
                for k, r in enumerate(RULES):
                    ax.text(1.035, k, f"{ns[k]:,}", transform=ax.get_yaxis_transform(),
                            color=GRAY, fontsize=9, va="center")
                    for w, _, c, m in styles:
                        y = k + (-.15 if w == "request" else .15)
                        cell = block.loc[w, r]
                        ax.plot([100*cell[GAP+"_lower"], 100*cell[GAP+"_upper"]], [y, y],
                                color=c, lw=1.6)
                        ax.plot(100*cell[GAP], y, m, color=c, ms=5)
        fig.text(.03, .082, "Numbers at right count eligible family and request pairs. Lines show pointwise 95% family bootstrap intervals.",
                 color=INK, size=9.3)
        fig.text(.03, .045, "Each exclusion removes matching clauses with any listed target word. The retrieved reviews stay fixed within wording.",
                 color=GRAY, size=9)
        fig.savefig(Path(folder)/"wording_exclusion.svg", metadata={"Date": None, "Creator": None})
        plt.close(fig)
