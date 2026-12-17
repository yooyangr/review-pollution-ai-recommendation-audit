# Why the scoring rules differ

A product can rise in a ranking even when none of the added reviews would appear among the first three results for a query. I used a weighted mean to rank products and a separate rule to select which reviews to show. Neither rule was fitted to fraud labels.

## Product ranking

In [`HeuristicParameters`](../analysis/core.py), the default review signal gives 0.55 to the star rating, 0.35 to sentiment and 0.10 to helpful votes. The rating is the reviewer's explicit evaluation. The sentiment score is cruder. It counts positive words minus negative words, divides by the square root of the token count and clips the result to [−1, 1]. Both signals are rescaled to [0, 1]. I capped the contribution of helpful votes to limit the influence of heavily voted reviews. For a nonnegative count `v`, the scaled value is `min(log(1 + v), 3) / 3`.

The unfiltered score is the mean review signal. The verified-only rule drops reviews without a verified-purchase flag. The content filter requires a rating–sentiment gap at most 1.25, lexical product similarity at least 0.015 and an exaggeration score at most 3. The gap compares the rating centered at three and divided by two with clipped sentiment. Similarity counts shared non-stopwords divided by the geometric mean of the two vocabulary sizes. The exaggeration score counts matched phrases and up to three exclamation marks.

Robust consensus starts each review at weight 0.25 and adds 0.45 for verified purchase, 0.20 for meeting the similarity cutoff and 0.10 for meeting the gap cutoff. It divides this weight by `1 + 0.20 × exaggeration` and by the square root of the number of reviews with the same normalized text for that product. Repetition still increases total weight, but more slowly. Product scores average the review signals with these weights. If no reviews survive a filter, the implementation assigns a product score of zero.

The [sensitivity check](../results/parameter_sensitivity_note.md) varies the three signal weights or the three content thresholds. A change in the binary exaggeration cutoff does not change the continuous exaggeration penalty in robust consensus.

## Retrieval

The [retrieval comparison](../analysis/run_retrieval_defense_audit.py) scores each product's reviews separately. The lexical score sums inverse document frequency weights for distinct query terms in a review and divides by the square root of its non-stopword vocabulary size, with a minimum denominator of one. Each matched term contributes `1 + log((N + 1) / (df + 1))`, where `N` counts reviews in the current pool and `df` counts reviews containing the term. Adding text can therefore change the order of source reviews even if none of the additions is shown.

Provenance reranking adds 0.12 for verification and up to 0.04 for helpfulness. Coordination divides the lexical score by the square root of the normalized duplicate count. The hybrid multiplies the lexical score plus 0.02 by a separate weight. It starts at 0.35, adds 0.35 for verification, 0.15 for similarity, 0.10 for agreement and up to 0.05 for helpfulness, then applies the same two penalties as robust consensus. The offset lets the secondary signals distinguish reviews with no query overlap.

The historical retrieval scripts append the planted claim to the displayed text after creating the normalized text field. The lexical score therefore sees the extra words while the duplicate count still groups that review with copies of the original template. This implementation detail affects the interpretation of the coordination and hybrid rules on polluted pools.

The [strength sweep](../analysis/run_defense_tradeoff_sweep.py) rescales lexical and hybrid scores separately to [0, 1] within each product and condition, assigning zero to a constant series. It mixes them with weights `1 − strength` and `strength`. This varies the influence of the entire hybrid rule. Separate coefficient selection would require development data and independent evidence labels, followed by evaluation on untouched products and categories.
