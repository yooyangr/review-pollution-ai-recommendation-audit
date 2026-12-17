# Evidence retention analysis plan, version 1.0

I wrote this plan after reconstructing the historical sample, replaying the earlier experiment and running a development pilot. It predates the new held-out analysis. This is a retrospective extension with several related descriptive comparisons. It was never preregistered.

## Design and decision rules

The inputs are the local Amazon Reviews 2023 files in [the audit](../results/retention/audit_counts.csv). The run manifest records content hashes. All previously sampled families go to development. The first 64 bits of a seeded SHA-256 digest reserve about one fourth of the rest for development. I exclude normalized copies shared across partitions from development. Keep each test family intact. Reviewers may recur. Compare historical samples descriptively and never pool them with new observations.

The earlier 60 families per category provide a continuity check using their original rows. For the expanded study, require eight distinct cleaned reviews and usable metadata. Apply all ten requests in each category to every eligible family, including families with sparse or absent mentions. These requests were drafted from the research questions and checked against the historical development sample before selecting test panels. I kept the rare requests. A pilot used the first 12 sorted anonymous development keys per category with 8 to 100 reviews. It checked counts, clipping, missingness, matching and contamination. Before freezing, I corrected a negation case involving the absence of missing items. No relevance weight is fitted.

1. **Frozen packets.** Use the original clean v3 and v4 panels. Tabulate review and clause changes. Overlapping panels preclude treating them as separate draws.
2. **Shopping requirements.** First keep retrieval fixed under the category query and vary the need used to score it. Then append the shopper's words to that query, with a separate hybrid arm. Compare each with its unexpanded counterpart at three slots. The principal reference set for all arms remains the generic lexical clean top three.
3. **Filter strength.** Mix the within-pool scaled lexical and hybrid scores from 0 to 1 in tenths. Match each clean family to each of the four historical five-record attacks. No shopper query uses target metadata. Evaluate clean retention separately from synthetic exposure. Rank reviews separately for each product family. Candidate order and losses on other products cannot affect its slots.

## Estimation

**How well does overall retention predict retention for a particular need?** Use the paired clean hybrid gap at 420 characters, within each category. Average over defined needs within family and then equally across families. Report means, medians, tails, sign proportions, absolute errors and within-family variation. At full strength compare Pearson and Spearman association on family means. Test the identity prediction and a development-only conditional mean of RER for each OER level, falling back to the development grand mean for empty levels. A small mean gap can conceal large individual errors. No equality or equivalence test is implied.

**Which settings meet the retention constraints?** Minimize mean any-injection exposure in development subject to mean OER or RER of 95% or 80%, or warning coverage of 80%. Break ties at lower strength. Also examine both categories jointly, and constraints on every individual requirement, requiring defined support for every cell. Report infeasibility. Apply each selection unchanged to both held-out categories. Separately check the historical 0.3 and 0.9. Report mean compliance separately from per-request compliance, including small denominators. Thresholds are policy examples.

**Exploratory comparisons.** Examine variation across requests, methods and categories, including reversals along the grid. Compare conditional coverage from paired request expansion with the same defense and the corresponding change in synthetic exposure. Split by baseline redundancy, pool size and review length. Use descriptive strata because few independent warning observations are expected. Inspect similarly retained methods on common families. An incoming mention can offset a lost one.

Use 4,000 paired family bootstrap draws within category, seed 6323, carrying the entire vector of within-family estimates together. Report marginal percentile intervals for means with at least 20 contributing families. Intervals condition on the selected policy, categories and these proxies. No p-values, simultaneous claims or selection of findings by significance. Raw count ratios supplement family means. See [definitions](retention_measures.md).

## Sensitivity

Repeat at depths 1, 3, 5 and 10 on common support, vary the floor to 5, 15 and 25, keep duplicate rows or collapse near matches, exclude shared wording, reverse the final tie break and compare random selection. Score full, 420- and 200-character windows, broader patterns, no negation reversal, paraphrased requests and an evaluation vocabulary excluding direct added-query hits. Stratify by purchase flag and evidence direction. Check an unrelated battery requirement. These checks assess measurement dependence. Neither a low negative-control rate nor agreement between lexical rules validates relevance.
