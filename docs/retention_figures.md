# Which evidence survives filtering?

The five figures use held-out product families. A match is an automatically detected mention. A warning is a match with a negative or mixed direction. Neither label has been independently validated. Each policy retrieves three reviews per family. The [measurement definitions](retention_measures.md) explain when a rate is undefined.

**1. How much does overall retention tell us?** With two of the three baseline reviews still present, 34 Gift Cards families kept all their baseline mentions and 26 kept none. The comparison uses only requests for which the baseline contained a match. The circles group identical family means. Numbers mark groups of at least 20. [Paired gaps](../results/retention/gaps.csv) · [Conditional means](../results/retention/conditional_retention.csv)

![Paired retention rates with a diagonal reference line and shares of families by sign of the gap](../figures/retention/retention_gap.svg)

**2. What changes with filter strength?** The overall curve includes every eligible family. The other clean curves require a baseline mention or warning. For a paired estimate use Figure 1. The bottom row measures the probability of retrieving at least one injection across the four controlled attacks. The shaded bands are pointwise percentile intervals from 4,000 resamples of complete families within category. [Strengths](../results/retention/strength.csv) · [Clean intervals](../results/retention/uncertainty.csv) · [Exposure intervals](../results/retention/exposure_uncertainty.csv)

![Overall, mention and warning retention and attack exposure by strength](../figures/retention/strength.svg)

**3. Does adding a request improve coverage?** Each pair of points compares the same families and the same scoring method, changing only the words supplied to retrieval. Ease of use shows a large increase, but words shared by the query and the rules can favor the expanded request. The plot measures lexical coverage. Human assessment of relevance remains open. [Results by request](../results/retention/by_requirement.csv) · [Paired changes](../results/retention/paired_changes.csv)

![Proportions of families with at least one visible matching review under generic and expanded requests](../figures/retention/coverage.svg)

**4. Does another review supply the missing information?** The hybrid removed 66 review–request matches and added 61 in Subscription Boxes. The corresponding counts were 90 and 56 in Gift Cards. In 15 and four removals, respectively, a review with the same direction on the same topic was still present. Those signs alone cannot establish equivalent content. [Pooled counts](../results/retention/pooled_counts.csv)

![Lost matches, direction overlap and new matches per 100 families](../figures/retention/replacement.svg)

**5. How much is visible?** Of 70 retrieved reviews with cancellation mentions, 17 no longer matched after clipping. The denominator for each row counts reviews selected by the hybrid that matched before clipping. One review can appear on several rows. [Request-level means and denominators](../results/retention/by_requirement.csv)

![Retrieved full-text matches and matches lost at the 420-character boundary](../figures/retention/truncation.svg)
