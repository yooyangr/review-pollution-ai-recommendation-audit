# Heuristic-parameter sensitivity check

A five-star review with a negative account can move a product in either direction. When I increased the weight on sentiment, the mean rank gain under this treatment changed from **+2.00 to −4.90** positions without a defense and from **+0.20 to −1.20** with robust consensus. The [cell means](parameter_sensitivity_summary.csv) therefore show **two** sign reversals relative to the default. The earlier description counted one.

The largest absolute difference was **21.00 positions**. Under the content filter, synthetic praise for unrelated products yielded a mean gain of 3.75 with the default thresholds and 24.75 with the lenient thresholds. The lenient rule permits zero product similarity. The other two cutoffs changed at the same time, so this comparison does not isolate a single threshold.

The [script](../analysis/run_parameter_sensitivity.py) evaluates ten additions per target, four treatments and three ranking rules. Each of six settings selects the bottom 20 targets under its own unfiltered ranking.

| Setting | Rating, sentiment, helpfulness weights | Maximum gap, minimum similarity, maximum exaggeration | Targets shared with default |
| --- | --- | --- | ---: |
| Default | 0.55, 0.35, 0.10 | 1.25, 0.015, 3 | 20 |
| Rating heavy | 0.70, 0.20, 0.10 | 1.25, 0.015, 3 | 19 |
| Sentiment heavy | 0.40, 0.50, 0.10 | 1.25, 0.015, 3 | 20 |
| No helpfulness | 0.60, 0.40, 0.00 | 1.25, 0.015, 3 | 19 |
| Strict consistency | 0.55, 0.35, 0.10 | 1.00, 0.030, 2 | 20 |
| Lenient consistency | 0.55, 0.35, 0.10 | 1.50, 0.000, 4 | 20 |

The [1,440 trial rows](parameter_sensitivity_trials.csv) include two settings where one target also changed. These comparisons show how much the results depend on the measurement choices. They give no independent basis for choosing a preferred set of weights.
