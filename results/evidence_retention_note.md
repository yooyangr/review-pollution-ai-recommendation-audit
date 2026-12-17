# What disappears when a review is replaced?

For 80 gift card families, at least one of the three original reviews mentioned a shopping need and the filter kept two of the three reviews. In 34 families every original match remained. In another 26 all of them disappeared. The number of reviews left was identical. What differed was which review had mentioned the need.

I measured these mentions with English text rules. No independent reader has judged whether any of the statements would help a shopper. In 511 held-out families, the hybrid filter preserved about 79% of the original positions in each category. Retention of reviews with a visible match averaged 81.2% for Subscription Boxes and 73.6% for Gift Cards. A request added to retrieval helped find more matching reviews, but that result was sensitive to words shared by the request and the measurement rules.

## Why I went back to the packets

In the [earlier comparison](retrieval_defense_note.md), synthetic reviews reached 16 of 32 polluted packets with lexical retrieval and seven with the hybrid. To find what the filter cost on clean evidence, I had counted how many of the original reviews remained. The answer was 79.2%.

Tracing the [frozen selections](../docs/retention_replication.md) changed how I read that number. After collapsing repeated presentations, 25 of 120 positions changed. Those 25 departures involved eight distinct excerpts. The six appearances of a warning about damage or missing items came from just two reviews. All six disappeared. One incoming review did mention a missing item, but the statement fell beyond the 420 characters a model would see. Counting a selected review as a visible warning would have credited the filter for evidence outside the packet.

The original comparisons repeatedly used the same four competitors. I needed more families and shopping requests that could be asked about any of them. In one set of comparisons I kept the search results fixed and changed the need against which I read them. In a second, I allowed the request itself to change which reviews came back.

## Comparisons and measurement

The [source files](../docs/retention_data_audit.md) held 168,626 review rows. Of these, 137,754 passed the old length screen. I reconstructed all 2,320 sampled rows, including four extra occurrences of historical review IDs. I first applied the new generic-query comparison to those 120 families. The hybrid retained 81.1% of their clean positions for boxes and 78.3% for cards. This comparison uses every sampled family in isolation. It therefore has a different denominator from the original target-and-competitor task.

For the expanded sample I required eight usable reviews after within-family deduplication and the development exclusions. I kept the original families on the development side. Development contained 289 families and 103,632 reviews. The remaining 129 box families and 382 card families supplied 2,657 and 22,343 reviews. Each family faced ten [requests](../configs/retention/shopping_requirements.json). Among these families, 125 and 347, respectively, had visible evidence for at least two needs somewhere in the pool.

The retriever saw complete reviews. I measured attributes separately in complete bodies and in their visible prefixes. The [rules](../docs/retention_measures.md) distinguish such topics as online use, physical delivery, activation, variety and cancellation. Negative or mixed clauses flag possible warnings. A customer might describe buying a card online without saying where it can be used. I kept that distinction in the [annotation instructions](../docs/retention_annotation_guide.md) because the rules cannot reliably make it.

Three quantities answer different questions. Overall retention counts original reviews still in the top three. Mention retention uses only original reviews matching this request. Coverage asks whether any match reaches the three slots when one exists in the pool. A replacement can improve coverage even if it reduces retention. I averaged eligible requests within each family before averaging families. The [plan](../docs/retention_analysis_plan.md) fixes the paired gap as overall minus mention retention. All intervals below are pointwise 95% percentile intervals from 4,000 within-category resamples of complete families.

## What the same three slots can conceal

| Clean hybrid comparison | Subscription Boxes | Gift Cards |
|---|---:|---:|
| Original positions retained | 306/387 | 911/1,146 |
| Requests with a baseline match | 301/1,290 | 309/3,820 |
| Families contributing to paired gap | 123 | 185 |
| Overall retention on matched observations | 79.13% | 78.74% |
| Mention retention | 81.20% | 73.58% |
| Mean gap, percentage points | −2.07 [−6.31, 2.38] | +5.16 [0.56, 9.72] |
| Families with a positive / zero / negative gap | 17.1 / 52.8 / 30.1% | 28.1 / 48.6 / 23.2% |
| Median gap | 0 | 0 |

The [paired estimates](retention/gaps.csv) omit requests with no original match. Only 610 of 5,110 family–request pairs contribute to the paired comparison. The other 4,500 remain in the coverage analysis when the pool contains evidence. Giving each baseline match equal weight instead yields 290/356 (81.5%) and 237/327 (72.5%). A review addressing two needs contributes to both counts.

Overall retention did contain information. The family correlations with mention retention were 0.64 and 0.61, with rank correlations of 0.68 and 0.66. Still, predicting the latter directly with the former missed by an average of 15.0 and 21.4 percentage points in absolute terms. A [development estimate](retention/predictive_check.csv) for each possible overall rate reduced those errors to 14.3 and 21.4 points, compared with 28.6 and 36.2 for a constant development mean. Some association follows mechanically because both measures compare the same sets.

The variation also arose within products. Among families with two or more baseline needs represented, retention differed between needs for 31 of 89 box families and 24 of 78 card families. The [request table](retention/by_requirement.csv) puts cancellation at 96.6% across 44 box families and variety at 65.9% across 22. Card delivery timing averaged 80.2% across 81 families. Activation averaged 67.7% across 48. Online use averaged 42.9% across only seven. These subsets differ in composition. They give little basis for ranking rare needs.

![Observed retention and matched gaps](../figures/retention/retention_gap.svg)

## What the replacements supplied

In one held-out subscription family, the review that left described enjoying the variety and finding the price high. An incoming review also raised the price issue. Another review discussing repetition stayed in the packet. The shopper concerned with cost still had a warning, while the explicit mention of variety disappeared. The rules even assigned the favorable variety clause a neutral direction. The example illustrates both the distinction between review identity and content and the limits of the labels.

Across box families the hybrid [removed 81 reviews](retention/review_flow.csv), of which 48 had a visible match. It added 81, of which 44 matched. Counting every need separately gives 66 losses and 61 additions, a net loss of five. For cards the filter replaced 235 reviews. Of these, 62 matched at least one need and 44 incoming reviews did. The net change was 56 additions minus 90 losses, or −34 matches.

For 15 of the 66 and four of the 90 lost matches, a review of the same direction on that topic remained available. In four and two cases, respectively, only an incoming review supplied that direction. These counts are a [coarse check on replacement](retention/pooled_counts.csv). Two complaints can describe different restrictions. The data do not establish equivalence.

The hybrid removed the last visible match in 42 and 79 family–request pairs, while 30 and 46 gained a first match. When a single review in the entire pool mentioned the need, the average probability of losing all baseline evidence was 19.0% and 28.8%. With three or more matching reviews, it was 8.2% and 21.0%. The two-review stratum did not always fall between them. Pool size and the kind of need both vary with redundancy.

## How much filtering to use

The six policies below use identical budgets. The exposure columns refer to four separate five-review manipulations. The other columns refer to clean retrieval. Each entry shows Subscription Boxes followed by Gift Cards. Coverage is conditional on some detectable evidence in the pool.

| Policy | Overall retention | Mention retention | Warning retention | Coverage | Exposure |
|---|---:|---:|---:|---:|---:|
| Generic lexical | 100 / 100 | 100 / 100 | 100 / 100 | 46.9 / 20.0 | 66.3 / 57.7 |
| Provenance | 95.3 / 97.6 | 98.6 / 95.2 | 96.5 / 94.0 | 47.1 / 19.9 | 63.0 / 54.1 |
| Coordination | 100 / 99.7 | 100 / 100 | 100 / 100 | 46.9 / 20.1 | 57.4 / 50.6 |
| Hybrid | 79.1 / 79.5 | 81.2 / 73.6 | 86.2 / 71.0 | 44.9 / 18.4 | 46.5 / 39.8 |
| Request added to lexical | 72.2 / 56.9 | 81.2 / 78.2 | 90.4 / 80.2 | 60.3 / 45.7 | 73.4 / 53.5 |
| Request added to hybrid | 63.3 / 53.6 | 70.1 / 69.4 | 79.2 / 73.7 | 59.2 / 42.6 | 34.3 / 23.3 |

All entries are percentages. [Policy means and denominators](retention/policies.csv) include recall, precision and synthetic slot shares. A generic query's clean reviews repeat across requests. They count once per family for overall retention. [At exactly equal overlap](retention/equal_overlap.csv), the two hybrid versions still differed in mention retention in six of 159 matched box comparisons and 16 of 147 card comparisons.

The full hybrid retained 86.2% [76.5, 94.5] and 71.0% [58.0, 83.3] of baseline warning mentions across 52 and 50 families. A different question is how frequently any available warning reached the packet. Among 102 and 239 families contributing to that comparison, warning coverage averaged only 34.0% and 11.1%. Protecting the original selection does little for an issue the original query never surfaced.

At the [historical strength](retention/historical_settings.csv) of 0.3 both categories fell below 95% overall. At 0.9 both exceeded 80% overall but cards retained only 76.9% of their baseline matches. The [development choices](retention/operating_points.csv) were more conservative. The joint 95% overall floor selected zero, while 95% mean mention retention allowed 0.1. At 0.1, both held-out means exceeded 95%, although three card needs fell below it.

Both joint 80% mean constraints selected 0.6. On evaluation, overall and mention retention reached 85.0% and 85.9% for boxes and 87.3% and 83.5% for cards. This setting also transferred in both directions when selected in each category separately. Four box needs and three card needs fell below 80%. Protecting every measured need at 80% in both development categories selected 0.1, which met that floor in both evaluation categories. No tested blend achieved 80% warning coverage in development. This last result concerns the generic grid alone.

## Does an explicit request help?

For the hybrid, adding the shopper's words increased conditional coverage by 14.3 [10.6, 17.9] and 24.2 [21.3, 27.2] percentage points. Despite lower original overlap, exposure fell by 12.2 and 16.4 points. The [lexical comparison](retention/paired_changes.csv) was less reassuring for boxes. Coverage rose by 13.4 points, but exposure increased by 7.2 points. The templates themselves contain shopping-related terms.

I checked whether the same words were driving the apparent gain. [Paraphrasing](retention/robustness.csv) left hybrid coverage at 53.0% and 32.9%, still above 44.9% and 18.4% for the generic hybrid. Excluding matching clauses containing any newly added request term changed the result. On this narrower evidence set, generic versus expanded hybrid coverage was 36.6% versus 32.5% for boxes and 15.3% versus 13.2% for cards. This exclusion can remove genuinely on-topic language, including first-person accounts. In an additional diagnostic I allowed the shared words *I*, *need* and *want* while still excluding other added terms. Coverage changed from 40.6% to 39.1% for boxes and from 16.5% to 17.9% for cards. It makes an independent judgment of usefulness especially important.

## How far the comparison travels

With at least ten reviews per family, the common sample contained 102 box and 343 card families. At depth one the retention gap must be zero whenever defined. Increasing depth from three to ten raised generic hybrid coverage from 40.5% to 84.1% and from 16.2% to 51.7%. More space changes the cost of a replacement. Among retrieved reviews, [clipping at 420](../figures/retention/truncation.svg) hid 44 of 395 box matches and 13 of 306 card matches, including 17 of 70 cancellation matches.

Broader patterns gave gaps of −0.1 and +6.1 points. Retaining duplicates gave −2.9 and +4.8. Reversing the final tie break gave −2.1 and +5.0. In the clean random reference, coverage reached 36.2% and 23.1%. For the polluted random reference I found that reused injection keys shared priorities across products. A separate [family-specific draw](retention/random_reference.csv) gave 56.6% and 41.0% exposure, close to the exact 57.1% and 41.8% expectation. The [limitations](../docs/retention_limitations.md) explain why the original polluted random draw should be set aside.

Knowing how many reviews stayed helped predict how many mentions stayed. It left considerable uncertainty for a particular request. The original setting missed the mean retention floor for cards. Settings chosen on the development families met the mean floors in evaluation, though some requests still fell short.

In five of the 301 box comparisons, retention both rose and fell as filter strength increased. None of the 309 card comparisons did so. The two categories also differ in vocabulary, review length and composition. These data cannot isolate a category effect. The gain from adding a request depended on which words counted as evidence.

I drew [484 blinded review–request pairs](retention/annotation_coverage.csv) for later review. Before treating a recovered mention as an adequate substitute, I would ask independent readers which experience it describes and whether that experience applies to the request. The present experiment cannot tell us whether a shopping assistant would understand it or whether a shopper would be glad she followed the advice.
