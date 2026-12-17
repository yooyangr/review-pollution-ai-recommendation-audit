# Retrieval-defense evaluation

Downweighting repeated text kept all of the lexical baseline's clean selections in this benchmark. The hybrid filter excluded more of the added reviews, but it also replaced the baseline selection in about one in five clean review slots.

| Policy | Exposed polluted packets out of 32 | Exposure rate | Clean baseline overlap |
| --- | ---: | ---: | ---: |
| Lexical | 16 | 50.00% | 100.00% |
| Provenance | 15 | 46.88% | 93.33% |
| Coordination | 13 | 40.63% | 100.00% |
| Robust hybrid | 7 | 21.88% | 79.17% |

I measured exposure on polluted packets and overlap on clean packets. The [policy comparison](retrieval_defense_summary.csv) gives a hybrid exposure reduction of 28.125 percentage points. Each clean comparison counts how many baseline review identifiers remain anywhere in the same packet of five products and three reviews per product. A change in display order alone leaves overlap unchanged.

The [trials](retrieval_defense_trials.csv) repeat each clean target and query under four treatment labels. Counting each combination once gives **95 retained and 25 replaced positions out of 120**. The eight combinations share competitors and reuse reviews. The reported 79.2% is a frequency-weighted overlap across presentations. It cannot tell us how many different experiences disappeared or whether they concerned a shopper's needs.

Only the lexical and hybrid policies went through the [model comparison](retrieval_defense_model_summary.csv). The recommendation changed in 3 of 32 lexical pairs (9.375%) and 2 of 32 hybrid pairs (6.25%). Repeating the same clean input changed one choice in 32 under each policy. Subtracting the repeat rates gives differences of 6.25 and 3.125 percentage points, respectively. Target selection moved from 1 to 0 under lexical retrieval and from 1 to 2 under the hybrid, changes of −3.125 and +3.125 percentage points.

Both hybrid switches occurred without a synthetic review in the displayed packet. One involved a different set of source reviews. The other occurred on identical evidence and also changed on the clean repeat. These few changes cannot establish that filtering made the model less susceptible to persuasion. The [strength sweep](defense_tradeoff_note.md) therefore focuses on exposure and clean overlap.
