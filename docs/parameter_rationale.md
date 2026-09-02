# Heuristic parameter rationale

The transparent baseline is intentionally inspectable. Its coefficients are not
estimated from labeled fraud outcomes and must not be interpreted as optimal
detector parameters.

## Ranking signal

The default review score weights star rating (0.55), lexicon sentiment (0.35),
and capped helpful-vote information (0.10). Rating receives the largest weight
because it is the platform's explicit structured evaluation; text sentiment is
secondary; helpfulness is capped to prevent a small number of highly voted
reviews from dominating. Alternative scenarios shift weight toward rating,
toward sentiment, or remove helpfulness.

## Content-consistency thresholds

The rating–sentiment gap, lexical product similarity, and exaggeration cutoffs
are coarse diagnostics. They are not truth labels. Strict and lenient scenarios
move all three thresholds in directions that respectively remove more or less
evidence. Conclusions that disappear under these changes should be treated as
parameter-dependent.

## Robust-consensus weights

The soft defense gives every review a nonzero base weight, then adds limited
credit for verified purchase, product relevance, and rating–text agreement.
Exaggeration and duplicate text reduce weight rather than triggering categorical
deletion. This encodes the normative choice that uncertain evidence should be
downweighted instead of declared false.

## Remaining limitations

The retrieval-stage credibility formula still contains heuristic coefficients.
The defense-strength sweep varies their aggregate influence but does not identify
each coefficient separately. A stronger follow-up would select parameters on a
held-out development set with human-reviewed relevance and provenance labels,
then evaluate once on untouched products and categories.
