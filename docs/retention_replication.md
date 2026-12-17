# What the hybrid filter retained

One review could leave the results for one query and stay in the results for another. I first counted those appearances the way the earlier experiment had. I then counted each review once to see how much the repeated appearances mattered.

## Reconstructing the comparison

The Subscription Boxes sample contains 1,154 rows from 60 families, including three exact duplicate rows. The original ranking placed four families at the bottom of the list. Each of those four targets appeared alongside the same four highest-ranked competitors. The eight families together contributed 148 eligible rows, or 147 distinct review IDs.

For each target, the earlier study asked one general shopping question and one question based on frequent words in the target description. Each candidate supplied three reviews. The four manipulation labels resulted in four clean presentations of each target and query, with candidate order shuffled. I matched the products across presentations and checked that each supplied the same ordered reviews. The 32 clean packets therefore reduce to eight overlapping comparisons. Even those eight share competitors and reviews. I treat them as descriptive observations.

The source for the published number is the clean condition of the [defense trials](../results/retrieval_defense_trials.csv). Within each task the original script divided the size of the intersection of hybrid and lexical review IDs by the number of distinct lexical IDs. It then averaged those fractions. Reordering the same reviews within a product incurs no loss.

I checked that calculation a second way. I matched each clean excerpt from the frozen v3 and v4 packets to the candidate's private review file using the first 420 characters, rating and purchase flag. Every selection resolved to one review ID. Both methods returned 15 distinct IDs per packet. The retained counts in the eight panels were 11, 14, 11, 13, 9, 13, 11 and 13. Multiplying each by four gives 380 retained appearances out of 480. Counting each panel once gives the same **95/120, or 79.17%**. The remaining 25 positions went to other reviews.

| Weighting | Clean overlap | What receives equal weight |
| --- | ---: | --- |
| Presentation | 79.17% | Each of 120 baseline positions |
| Target and query | 79.17% | Each of eight comparisons, all with 15 positions |
| Family | 80.73% | Each of eight families after averaging within family |
| Pooled unique review | 87.80% | Each of 41 distinct baseline IDs, counted as kept if seen anywhere in the hybrid results |

The 25 removals involved just **eight distinct excerpts**. Three of those reviews were still visible in a different comparison. The 25 additions involved ten distinct excerpts. Five had never appeared anywhere in the baseline results. Both methods returned 41 distinct reviews across panels, with 36 in common. The pooled measure ignores which query received a review, so it cannot tell us whether a particular shopper could still see it.

[Overlap](../results/retention/historical_overlap.csv) · [Panel and family counts](../results/retention/historical_panels.csv) · [Task averages](../results/retention/historical_tasks.csv) · [Family averages](../results/retention/historical_families.csv)

## Checking the implementation

The original lexical functions both sort by decreasing score, helpful votes and review ID. For a tie on all three, v3 also sorts by decreasing source index, whereas v4 leaves tied rows in input order. The two functions produced the same ordered evidence across all 64 clean and polluted tasks. Reversing the review ID tie-break in both policies changed no clean selections. Neither did dropping exact duplicate rows before rescoring these eight candidate pools. Matching visible excerpts returned the same overlap as the full source IDs. Truncation can still hide a statement in a correctly matched review.

The [replay](../analysis/retention/reproduce_original_results.py) uses the original scoring functions and manipulation templates. It preserves the original handling of the canary phrase, which was appended after the duplicate key had been computed. For a clean comparison the script checks the selected evidence against each saved packet. For a polluted comparison the synthetic review count and the ordered contents must also agree. Both 64-packet files matched. If those private files are absent, the code reconstructs them in memory and marks the check as reconstructed only.

The [checks](../results/retention/historical_checks.csv) also cover all 256 defense trial rows, four defense summaries, 352 strength trials in each category, both 11-point curves, the combined curve and the four transfer rows. Numeric comparisons use absolute and relative tolerances of 1e-12. Recomputing the Subscription Boxes choices gave strengths 0.3 and 0.9 at the 95% and 80% floors. On Gift Cards those strengths retained 91.67% and 78.33% respectively. The historical percentages describe evidence overlap in these panels. They do not measure the accuracy of the reviews or the quality of a purchase.

## Which mentions disappeared?

I kept the original queries and all retrieved reviews fixed. For each of the 40 family appearances in eight panels, I applied ten shopping requirements to the excerpts in each packet. The [rules](retention_measures.md) identify mentions and possible warnings automatically. A review can count under more than one requirement and appear in several panels.

The lexical packets contained 129 visible review–requirement matches. The hybrid kept 85 (65.9%), removed 44 and introduced 19. Among 25 visible matches flagged as warnings, it kept nine and introduced four others. Of the 400 family–panel–requirement combinations, 117 began with at least one match. Thirty-five lost their last match. Nine previously uncovered combinations gained one, leaving 91 covered. These are counts of appearances on highly overlapping panels.

The rule for damaged or missing items illustrates how easily repetition can exaggerate a result. All six warning appearances disappeared, yet those six came from just two reviews. In one newly retrieved review the rule first detected a possible warning about missing items beyond character 420. The visible packet could not supply it. For gift suitability all 17 appearances remained, drawn from just three reviews. One added review with a variety mention raised coverage for that need from one to five of the 40 family appearances.

I also counted clauses within a review. The 44 removed matches contained 52 matching clauses. After collapsing repeated directions within each family appearance and requirement, 51 directions appeared in the removed group. One was also present in a retained review and four others reappeared only in the additions. This coarse check cannot tell whether two reports of the same sign describe equivalent experiences.

The [appearance table](../results/retention/historical_mentions.csv) gives full and visible counts, with blank rates for empty denominators. The [distinct-review table](../results/retention/historical_unique_mentions.csv) counts each ID once within a status. The statuses can overlap across panels. See the [reproduction instructions](retention_reproduction.md) to rerun both checks.
