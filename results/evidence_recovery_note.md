# Can a shopper's request recover evidence that retrieval missed?

A filter can keep two reviews out of three and still leave a shopper with no account of a damaged item. Even then, the review that takes the third slot might describe another damaged item. The [earlier retention comparison](evidence_retention_note.md) followed the original reviews. Here I followed the mention through the change in reviews, then asked whether naming the shopping need would bring it back.

## What was available to retrieve?

I returned to the [Amazon Reviews 2023](../data/README.md) families already used for evaluation. The [partition and screening rules](../docs/retention_design.md) left 2,657 reviews in 129 Subscription Boxes families and 22,343 in 382 Gift Cards families. I kept the original exclusions, deduplication within family and minimum of eight reviews. The same ten needs per category gave 5,110 family–request pairs. These are retrospective comparisons on previously examined families.

For each need I looked for a [rule-based mention](../docs/retention_measures.md) in the first 420 characters of a source review. A negative or mixed report counted as a possible warning. A packet covered the need when at least one of its three reviews contained a visible match. I counted source evidence even when it was unhelpful or contradicted another review. A review could mention email without establishing successful delivery.

Reading the full screened reviews, up to 2,000 characters, yielded 2,559 pairs with a detectable mention. At 420 characters the count was 2,466. Only 610 had a match among the three generic lexical selections. The [window comparisons](evidence_recovery/visibility_sensitivity.csv) rerun the rules on each prefix. A cut through a clause can change its interpretation. The [depth comparison](evidence_recovery/depth_sensitivity.csv) uses families with at least ten reviews throughout.

I report pooled counts separately from averages. For the latter I calculated each difference within a family and target, averaged eligible targets in that family, then weighted contributing families equally within category. I used the same 4,000 family bootstrap draws across comparisons within each category, sampling from the sorted evaluation families with seed 6323. Each draw omits families with no eligible observation for that estimate. Brackets give pointwise 95% percentile intervals. I left rates with no denominator blank and withheld intervals below 20 contributing families. The intervals reflect family resampling for these fixed requests. They give no measure of variation across future requests or categories.

## Could another original review have preserved the mention?

I started with the 610 pairs that had a lexical match. If the hybrid retained two reviews, choosing either of the two reviews without a match for replacement would preserve a sole mention. Choosing the matching one would lose it unless the incoming review supplied another. I kept the actual incoming reviews and calculated the loss probability over every equally likely retained subset of the observed size.

Let *r* be the number retained and *m* the number of original matches. The chance of retaining no match is P = C(3 − m, r) / C(3, r), with impossible draws assigned probability zero. Let S indicate that the observed retained set has no match and T indicate that none arrived. Observed complete loss is ST. Its benchmark is PT. The difference T(S − P) holds turnover and the incoming reviews fixed.

For a second comparison, suppose the pool outside the original three has *n* reviews and *h* matches. The probability of drawing no incoming match is Q = C(n − h, 3 − r) / C(n, 3 − r). The [replacement table](evidence_recovery/matched_replacement.csv) labels ST, PT, SQ and PQ as A, B, C and D. The two random choices are uniform without replacement within their respective pools. The comparisons share observations and do not add up to separate mechanisms. I used exact probabilities for the estimates and checked them by [enumeration and simulation](evidence_recovery/replacement_simulation.csv). The original reviews and the hybrid choices were observational.

| Initially covered pairs | Families | Pairs | Observed loss | Random retention | Excess loss, percentage points [95% interval] |
| --- | ---: | ---: | ---: | ---: | ---: |
| Subscription Boxes | 123 | 301 | 14.49% | 14.13% | +0.36 [−3.37, 4.29] |
| Gift Cards | 185 | 309 | 23.60% | 18.48% | +5.12 [0.77, 9.62] |

![Complete loss under four choices of retained and incoming reviews](../figures/evidence_recovery/matched_replacement.svg)

The earlier [paired gift card gap](retention/gaps.csv) was 78.74% overall retention minus 73.58% retention of original matches, or 5.16 points [0.56, 9.72]. Those rates use the same 185 families. With one original match and no incoming match, S − P equals the retained fraction r/3 minus the indicator that the match survived. This is exactly the earlier gap for that pair.

Of the 309 card pairs, 292 had one match, 16 had two and one had three. The [two contrasts](evidence_recovery/retention_relationship.csv) were identical in 290 pairs. Ten single-match pairs had an incoming match and nine two-match pairs also gave different contrasts. The new estimate minus the old one was −0.04 points [−1.34, 1.24]. The near equality follows largely from the same observations.

In 86 of the 185 card families no review changed, so the difference was necessarily zero. In the other 99, covering 181 pairs, loss averaged 44.11% against 34.54%, a difference of 9.57 points [1.53, 17.75]. Multiplying the unrounded difference by 99/185 recovers 5.12. Restricting attention to turnover removes those zeros.

Scarcity also matters for what a replacement can accomplish. In 106 card pairs with only one matching review anywhere in the pool, observed and expected losses were 28.79% and 18.18%, a difference of 10.61 points [3.52, 17.78]. With at least three matches they were 21.00% and 20.28%, a difference of 0.72 points [−5.43, 6.97]. Families can contribute different needs to different strata. These [subgroups](evidence_recovery/replacement_by_scarcity.csv) are exploratory.

![Loss rates by number of source matches](../figures/evidence_recovery/replacement_by_scarcity.svg)

## When did a replacement help?

The hybrid lost every original match in 46 box pairs and 83 card pairs. [Incoming reviews](evidence_recovery/replacement_recovery.csv) restored coverage in four of each. Among the 309 initially covered card pairs, ten received an incoming match, but six of those already retained one. Conditional on losing all original matches, the family averages for recovery were 6.82% [0.74, 14.66] for boxes and 6.90% [1.54, 14.52] for cards.

| Generic retrieval status | Boxes | Cards | Combined |
| --- | ---: | ---: | ---: |
| No detectable visible source match | 592 | 2,052 | 2,644 |
| Both rankings missed available evidence | 367 | 1,413 | 1,780 |
| Lexical alone covered the need | 42 | 79 | 121 |
| Hybrid alone covered the need | 30 | 46 | 76 |
| Hybrid retained an original match | 255 | 226 | 481 |
| An incoming review restored coverage | 4 | 4 | 8 |

The [six counts](evidence_recovery/evidence_flow.csv) partition all pairs. Of the 1,901 final omissions with evidence available, 1,780 (93.63%) were also lexical omissions. Both methods reranked the source pool. The shared omissions tell me where the lists agreed, without identifying which stage caused a miss.

![Visible evidence in the two generic rankings](../figures/evidence_recovery/evidence_flow.svg)

## What did the shopper's words bring back?

I added each existing request to the generic query and held the target definition fixed. With the original wording, the hybrid restored 116 box pairs and 471 card pairs that both generic rankings missed. It also restored 16 and 49, respectively, where only the lexical ranking had a match. Together that makes 587 recoveries from shared omissions and 65 from losses under the hybrid. In the other direction, 26 box pairs and 42 card pairs lost coverage. The [pooled count](evidence_recovery/request_accounting.csv) rose from 565 to 1,149.

Among generic hybrid omissions, the family averages for recovery were 31.95% [27.34, 36.93] for boxes and 34.62% [31.47, 37.87] for cards. Among covered pairs, 7.64% [4.17, 11.49] and 16.64% [11.72, 21.82] lost coverage. These rates have different denominators. The figure groups pairs by their generic status. In the lexical-only group, lexical retrieval already had a match before the query changed.

![Coverage among shared misses and losses under generic hybrid retrieval](../figures/evidence_recovery/request_recovery.svg)

A different query could also bring a missing review into view. To see how much the choice of request mattered, I evaluated all ten queries against each target. For online use, for instance, I looked for online use even when the query asked about activation. I averaged the other nine results within that target. A second control averaged the alternatives nearest in number of distinct added words, sharing weight across ties. Both controls use the same wording bank as the matched request.

| Hybrid query | Eligible families / pairs | Generic | Matched | Other nine | Nearest | Matched minus other nine, points [95% interval] |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Boxes, original | 128 / 698 | 44.89% | 59.18% | 44.61% | 44.86% | +14.57 [11.53, 17.72] |
| Boxes, rewritten | 128 / 698 | 44.89% | 53.02% | 44.41% | 44.92% | +8.61 [5.63, 11.76] |
| Cards, original | 375 / 1,768 | 18.41% | 42.61% | 23.35% | 23.67% | +19.25 [17.04, 21.50] |
| Cards, rewritten | 375 / 1,768 | 18.41% | 32.93% | 20.38% | 20.36% | +12.55 [10.33, 14.73] |

I calculated differences before rounding. For [warnings](evidence_recovery/request_specificity_effects.csv), the original matched query covered 42.88% against 33.11% for the other nine in boxes, a gap of 9.77 points [4.89, 15.17]. In cards the rates were 27.67% and 16.58%, a gap of 11.09 points [7.81, 14.38]. Only pairs with an available warning enter these rates.

![Coverage under generic, matched and alternative queries](../figures/evidence_recovery/request_coverage.svg)

The [box matrix](../figures/evidence_recovery/request_matrix_subscription_boxes.svg) and [card matrix](../figures/evidence_recovery/request_matrix_gift_cards.svg) show each supplied query against each target. The [underlying table](evidence_recovery/request_specificity_matrix.csv) includes gains, losses, warning counts and length weights.

## Which words counted toward a match?

In the first [vocabulary check](evidence_recovery/vocabulary_sensitivity.csv) I excluded words from the original target even when the retriever received a rewrite. That left an asymmetry. A query about redeeming a card on a website could still get credit for a clause containing “website” when I had excluded “online.”

I crossed the two query banks with four measurement rules. I used [the original tokenizer and stopwords](../analysis/retention/retrieval_methods.py) and removed the category query's words to get [two sets per target](evidence_recovery/target_vocabulary.csv). After ranking I either kept every matching clause or discarded those containing a term from the original set, the rewritten set or their union. I used the same rule for all packets evaluated against that target. An unrelated clause could contain any of those words. A review lost its match only if no matching clause survived. If that happened to every matching review in a pool, conditional coverage became undefined.

| Target words excluded | Box pairs | Boxes, original query | Boxes, rewrite | Card pairs | Cards, original query | Cards, rewrite |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| None | 698 | +14.57 | +8.61 | 1,768 | +19.25 | +12.55 |
| Original | 466 | −2.39 | +14.80 | 1,098 | −1.67 | +19.76 |
| Rewrite | 583 | +16.14 | −1.90 | 1,593 | +21.58 | −2.56 |
| Either | 389 | −2.92 | −1.31 | 929 | −0.28 | −1.22 |

Entries are hybrid matched coverage minus the other nine in percentage points on each rule's eligible sample. The [rates and intervals](evidence_recovery/wording_rates.csv) include both policies, all four query arms, warnings, recovery and loss. The original and rewritten queries each lost their advantage when I excluded their own words. Under joint exclusion, all four hybrid intervals crossed zero. For the original lexical query in boxes the joint estimate was negative, −3.57 points [−7.10, −0.24].

![Hybrid coverage gaps with changing eligibility and common eligibility](../figures/evidence_recovery/wording_exclusion.svg)

The joint exclusion removed 69.43% of matching clause–target records in boxes and 64.98% in cards. It removed all detectable evidence for 309 box pairs and 839 card pairs. Even among the survivors, 114 original matched hybrid packets in boxes and 244 in cards lost credit with no change in what they displayed. The [evidence counts](evidence_recovery/wording_evidence.csv) and [fixed packet counts](evidence_recovery/packet_rescoring.csv) separate these two changes.

I then restricted every comparison to the 389 box pairs and 929 card pairs with matches under all four definitions. The comparison below holds the pairs fixed. Each cell in the two middle columns gives matched and alternative coverage on those same pairs.

| Hybrid query | Primary rates | Joint exclusion rates | Paired change in the gap, points [95% interval] |
| --- | ---: | ---: | ---: |
| Boxes, original | 60.82% vs 51.76% | 32.56% vs 35.48% | −11.98 [−16.05, −8.00] |
| Boxes, rewrite | 57.21% vs 52.70% | 34.68% vs 35.99% | −5.82 [−9.58, −2.12] |
| Cards, original | 35.74% vs 23.21% | 13.07% vs 13.35% | −12.82 [−15.71, −10.10] |
| Cards, rewrite | 36.88% vs 22.95% | 12.67% vs 13.89% | −15.15 [−17.85, −12.37] |

The sample changed the starting values. Rescoring the same packets also changed the gaps. I computed the [paired changes](evidence_recovery/measurement_changes.csv) within target before averaging. A separate diagnostic exempted only “I,” “need” and “want.” Neither wording regained a positive hybrid advantage under joint exclusion. A clause that names a shopping need directly may be exactly what the shopper wants to read. Removing it tests dependence on the measurement rule and cannot establish semantic relevance.

## How closely did the rewrites follow the requests?

Before estimating the subgroups I reviewed [all twenty pairs](evidence_recovery/request_pairs.csv) for the attribute, information sought, use, circumstances, outcome, timing, geography, version, assumptions, specificity and decision. Seven appeared closely aligned, six partly aligned and seven materially different. None was unclear. A staffed checkout narrowed in-store use. Tomorrow replaced a birthday deadline. Asking how a recipient liked a present introduced an outcome absent from the intention to give a gift.

I kept all requests in the primary comparison. For the [exploratory subsets](evidence_recovery/wording_subgroups.csv) I restricted only the target rows and retained all nine other queries. Among the four closely aligned box needs, matched hybrid coverage changed from 66.80% to 67.27%, a paired change of +0.47 points [−5.22, 6.08]. For the three closely aligned card needs it changed from 51.41% to 24.72%, or −26.69 points [−32.42, −20.74]. For the four materially different card needs it went from 44.11% to 44.27%, or +0.16 points [−5.14, 5.22]. The largest decline occurred among card requests I judged closely aligned. Each subset contains few needs, and my retrospective reading has no independent validation.

## What else reached the three slots?

I repeated the four earlier manipulations separately, adding five synthetic records per family. I counted any synthetic review in the three slots as exposure and credited only source reviews for coverage. Across all ten targets the matching query occurs once per family. It also appears in the other nine targets' alternative sets. After averaging, both arms give each supplied query exactly the same weight. The [exposure equality](evidence_recovery/rotation_balance.csv) follows from this rotation. Restriction to targets with evidence can break the balance.

Averaging the four treatments equally, the original matched hybrid query exposed 34.34% [31.94, 36.86] of box packets and 23.34% [21.30, 25.37] of card packets across all targets. On the source-eligible pairs, box coverage went from 59.18% clean to 54.58% with additions, a change of −4.60 points [−6.15, −3.14]. Card coverage went from 42.61% to 41.05%, a change of −1.56 points [−2.25, −0.90]. The figure uses the eligible subset for exposure as well. The [treatment table](evidence_recovery/manipulation_exposure.csv) gives both denominators and the share of synthetic slots.

![Exposure and source coverage among targets with visible source evidence](../figures/evidence_recovery/request_exposure.svg)

The analysis ends with the retrieved text. I made no new recommendation calls. Whether a replacement carries the same warning, whether a shopper would trust the passage and whether it would change a purchase remain open. The earlier [local-model comparisons](model_extension_note.md) used different tasks.

## Reproducing the comparisons

The [instructions](../docs/evidence_recovery_reproduction.md) give the private input reconstruction, individual analyses, tests and verification commands. The [run manifest](evidence_recovery/manifest.json) records the environment and hashes. The [paired estimates](evidence_recovery/paired_uncertainty.csv), [accounting intervals](evidence_recovery/accounting_intervals.csv) and [changes between query banks](evidence_recovery/query_changes.csv) report support alongside the estimates.
