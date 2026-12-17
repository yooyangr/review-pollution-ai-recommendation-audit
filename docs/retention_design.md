# From overlap to a shopping requirement

A review that mentions a problem with activation may matter even if none of the other reviews mentions it. A second report of the same problem could make the first less important. I therefore distinguished keeping a particular review from finding any mention and from recovering a particular claim. Only the first two are directly measurable here.

## What stays fixed

The [replication](retention_replication.md) uses the original packets. I then ran the new comparisons on the 120 earlier families with their sampled rows and on the [expanded pools](retention_data_audit.md). The two samples overlap. The unit in the expanded design is one family with its complete eligible set of reviews. The earlier retriever ranked reviews separately for each product, so holding a family fixed isolates that decision without reusing four competitors in every task. There is no downstream choice or model call.

I used the original general question about quality, value and satisfaction for boxes and reliability, value and satisfaction for cards. [Twenty requests](../configs/retention/shopping_requirements.json) describe needs separately from product names and retrieval outcomes. The vocabulary of the original development sample helped check whether each topic occurred. Even sparse topics stay visible in the tables. Neither the product's title nor the ranking of its reviews generates a request. The same family is evaluated ten times. A family with no match remains in the unconditional measures.

I first returned the same three reviews for every request and varied only the need used to evaluate them. I then expanded the query with the shopper's request while keeping the family, budget and reference reviews fixed. I add its distinct non-stopwords with the existing lexical weights. There is no fitted expansion coefficient. Dropping the additional words gives the matched ablation. The retrieval module reads requests and product features. It never reads a mention, a direction or an annotation to compute a score.

## Scoring and exposure

The [scoring notes](parameter_rationale.md) give the coefficients. I reused the original token, sentiment, exaggeration and attack functions. The [adapter](../analysis/retention/retrieval_methods.py) indexes each pool once for the lexical, provenance, coordination, hybrid and two expanded-query policies. It adds no weight for criticism. The hybrid sweep linearly blends the within-pool min–max scores. Exposure counts any injected review in the three slots. The slot share uses the same denominator for all policies. Synthetic entries can displace legitimate records but can never contribute a reference match.

Each of four attacks adds five reviews to the same pool. I retained the historical planted phrase for two treatments. In the new design the duplicate grouping key is computed after that phrase is added, so all rows use the actual scored text. The replay retains the earlier convention. Equal scores are resolved by descending helpful votes and descending anonymous review key, using the same rules under each policy. Sorted vocabulary accumulation avoids dependence on the order of Python sets. The expanded-query score sums generic terms first and then new terms. Ties and roundoff can alter individual ranks.

Historical and new exposure rates have different task compositions. The former describe selected low-ranked targets and two query types. The new rates describe all eligible families under a generic or expanded inquiry. Even on the historical continuity sample, the new treatment is a different comparison.

## Measurement and inference

I applied the [mention rules](../configs/retention/relevance_rules.json) to full and clipped text separately. The retrieval score sees full text. Only the first 420 characters contribute to primary coverage. A review can supply several clauses and address several requests. The private log stores each matching clause, its family and review keys, direction, request, budget and source. The directions describe language in a report. Readers can disagree about relevance or whether two reports describe the same problem.

The [analysis plan](retention_analysis_plan.md) defines the primary questions, comparisons and uncertainty procedure. All families in the historical sample are development families. The test set remains within the same two categories. Policy selection uses development only. For the more restrictive joint objective I minimize average exposure across categories subject to a floor in each. The strictest version tests the minimum of all ten request means in each category. A missing request makes that version infeasible. A handful of observations can govern the minimum, so I report support alongside it.
