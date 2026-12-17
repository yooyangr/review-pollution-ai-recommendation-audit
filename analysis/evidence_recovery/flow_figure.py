"""Pooled evidence transitions for the original three-slot clean comparison."""
from io import BytesIO

import matplotlib.pyplot as plt


def draw(tables, out):
    data = tables["evidence_flow"]
    rows = data[(data.category == "combined") & (data.evidence == "mention")]
    if len(rows) != 1:
        raise ValueError("Expected one pooled primary mention comparison")
    r = rows.iloc[0]
    n = int(r.pairs)
    if not n or sum(r[key] for key in "ABCDEF") != n:
        raise ValueError("Transition counts must partition all eligible requests")

    ink, muted, line = "#142C42", "#455F73", "#D4DFE6"
    missing, lost, kept, gained = "#617486", "#A74918", "#21659B", "#006B5E"
    with plt.rc_context({"font.family": "DejaVu Sans"}):
        fig, ax = plt.subplots(figsize=(12, 6.6))
        fig.subplots_adjust(left=0, bottom=0, right=1, top=1)
        ax.set(xlim=(0, 1000), ylim=(550, 0))
        ax.axis("off")

        def label(x, y, text, size=12, color=ink, bold=False, align="left"):
            ax.text(x, y, text, fontsize=size, color=color, ha=align, va="center",
                    weight="bold" if bold else "normal")

        def rule(y):
            ax.hlines(y, 26, 974, color=line, linewidth=1)

        label(26, 34, "Which visible mentions survived retrieval and filtering?", 20, bold=True)
        label(26, 71, f"{n:,} family–request pairs across {r.families:,} families in both categories"
              f"   ·   {r.depth} reviews per packet   ·   First {r.window:,} characters", 12, muted)
        label(26, 101, f"The source pool contained a visible match for {r.available:,} pairs. "
              f"Lexical retrieval displayed {r.initial:,} of them.", 13)

        label(26, 149, "Starting group", 12, muted, True)
        label(282, 149, "After hybrid filtering", 12, muted, True)
        label(650, 149, "Pairs", 12, muted, True, "right")
        label(705, 149, "Share of all pairs", 12, muted, True)
        for y in (167, 218, 315, 456):
            rule(y)

        def start(y, text, count):
            label(26, y - 10, text, bold=True)
            label(26, y + 11, f"{count:,} pairs", 11, muted)

        start(192, "No match in the pool", r.A)
        start(267, "Lexical retrieval missed", r.initial_miss)
        start(385, "Lexical retrieval found", r.initial)

        def state(y, key, text, color):
            count = int(r[key])
            share = count / n
            label(282, y, key, color=color, bold=True)
            label(312, y, text)
            label(650, y, f"{count:,}", align="right")
            # Common 0 to 100% scale. Small groups retain their exact endpoint.
            ax.hlines(y, 705, 883, color=line, linewidth=1)
            end = 705 + 178 * share
            ax.hlines(y, 705, end, color=color, linewidth=2)
            ax.scatter([end], [y], color=color, s=32, zorder=3)
            label(974, y, f"{share:.2%}", align="right")

        state(192, "A", "No visible match available", missing)
        state(245, "B", "Both methods missed the evidence", missing)
        state(289, "D", "An incoming review gave the first match", gained)
        state(341, "C", "The last visible match disappeared", lost)
        state(385, "E", "An original matching review remained", kept)
        state(429, "F", "A replacement restored the match", gained)

        label(26, 489, f"Among {r.final_missing:,} omissions despite available evidence, "
              f"{r.B:,} were missed by both methods and {r.C:,} followed a lexical match.", 12)
        label(26, 521, "A replacement counts when it mentions the same need. "
              "It may describe a different experience.", 11, muted)
        buffer = BytesIO()
        try:
            fig.savefig(buffer, format="svg", metadata={"Date": None})
        finally:
            plt.close(fig)
    with (out / "evidence_flow.svg").open("xb") as target:
        target.write(buffer.getvalue())
