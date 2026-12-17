# Cross-category threshold transfer check

Neither setting chosen for Subscription Boxes met its clean retention floor in Gift Cards. I carried both strengths over unchanged before looking for a common setting.

| Floor | Strength | Subscription Boxes retention | Gift Cards retention | Subscription Boxes exposure | Gift Cards exposure |
| --- | ---: | ---: | ---: | ---: | ---: |
| 95% | 0.3 | 95.0% | 91.7% | 43.75% | 37.5% |
| 80% | 0.9 | 80.0% | 78.3% | 25.0% | 25.0% |

The [Gift Cards sample](../data/README.md) contained 1,166 reviews across 60 product families. Only four targets and four shared competitors entered the retrieval comparisons in each category. The [second sweep](../analysis/run_cross_category_validation.py) kept the scoring rule, eleven strengths, five candidates per task and three reviews per candidate. It adapted the queries and promotional or complaint wording to the category. The unrelated-product treatment retained the original synthetic templates.

Each [curve](cross_category_defense_curves.csv) summarizes 32 repeated scenarios per strength. Across the eleven matched settings, the Pearson correlations between categories were 0.83 for exposure and 0.96 for retention. Both curves reuse the same products at every strength. A similar pattern across settings can coexist with failure at a particular [threshold](cross_category_threshold_transfer.csv).

I then limited the comparison to strengths meeting the floor in both categories. I minimized mean exposure across categories, breaking ties by lower maximum exposure and then lower strength. The 95% rule selected **0.1** with mean exposure of **46.9%**. The 80% rule selected **0.7** with **28.1%** mean exposure. Both choices use the same data that identified the transfer failures. They need testing on new products.

Counting how many reviews survived still left a question about the content of the replacements. A shopper waiting for a gift card to arrive may care about a delay even if several other reviews describe successful redemption. I [reconstructed the original selections](../docs/retention_replication.md) and then [compared what the filter kept for different requests](evidence_retention_note.md).
