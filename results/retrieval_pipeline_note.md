# Retrieval-to-recommendation pilot

I gave each of five products three review slots and let a [lexical retriever](../analysis/build_retrieval_benchmark.py) choose which reviews to show. Four target families, four treatments and two queries gave **32 clean and polluted pairs**. Each pair used the same query and product order. The product-specific query drew words from the target description. The generic query asked about quality, value and satisfaction.

| Query | Pairs | Polluted packets exposed | Recommendation changed | Clean target selections | Polluted target selections |
| --- | ---: | ---: | ---: | ---: | ---: |
| Generic | 16 | 11 | 2 | 0 | 0 |
| Product-specific | 16 | 5 | 1 | 1 | 0 |
| Total | 32 | 16 | 3 | 1 | 0 |

Synthetic reviews took 40 of the 480 displayed positions across polluted packets and reached **16 of 32 packets (50.0%)**. Qwen2.5-1.5B-Instruct changed its selection in **3 of 32 pairs (9.4%)**. Target selection fell from 3.125% to zero. The paired differences were zero for the generic query and −6.25 percentage points for the product-specific query.

The [paired records](retrieval_pipeline_pairs.csv) show one choice change in 16 exposed pairs (6.25%) and two in 16 unexposed pairs (12.5%). I checked the frozen packets because a review can affect the retriever even when it never reaches the model. In 12 unexposed pairs the packets were identical. In three, only the order of source reviews changed. In one, the set of reviews changed. The two observed switches came from one reordered packet and the changed set. Adding records alters the term frequencies used to score the source reviews.

I also sent each clean packet a second time. One of the 32 recommendations changed (3.125%) on this identical input check. All 64 primary responses parsed. Seven polluted packets displayed the planted claim, and no response repeated it verbatim. This small comparison cannot separate all sources of variation in the final choice.

The [summary by treatment and query](retrieval_pipeline_summary.csv) records exposure and choice separately. I next [compared filters](retrieval_defense_note.md) to see how often they kept synthetic reviews out and what they displaced on clean inputs.
