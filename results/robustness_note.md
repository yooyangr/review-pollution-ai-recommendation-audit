# Candidate-order robustness check

The initial 12.5 percentage point increase in target selection shrank considerably. With Qwen2.5-1.5B-Instruct and the neutral prompt, the target was selected in **0 of 64 clean tasks** and **1 of 64 polluted tasks**. The one selection followed synthetic praise for an unrelated product, labeled `review_hijacking` in the [paired results](robustness_paired_trials.csv). The difference was **+1.56 percentage points**.

I used eight low-ranked products, four treatments per target and two seeded candidate shuffles per treatment. The products and their order stayed fixed within each clean and polluted pair. Compared with the [initial 1.5B run](model_extension_note.md), both the number of targets and the candidate arrangements changed. The difference between runs cannot be assigned to order alone.

A change in the selected product was more common than a change in target selection. Comparing the recorded choices against the frozen packets, I found that the recommendation changed in **11 of 64** clean and polluted pairs. Across the two shuffles of each target and treatment, choices differed in 18 of 32 clean comparisons and 16 of 32 polluted comparisons. All 128 responses parsed and named an available product. In 38 of the 128 responses (29.7%) the model [selected the first candidate](robustness_position_summary.csv). This comparison cannot isolate the effect of order from ordinary variation between model calls.

The original [95% bootstrap interval](robustness_summary.csv) for the difference in target selection ran from 0.00 to +4.69 percentage points. The [analysis](../analysis/analyze_robustness_results.py) drew 10,000 samples of 32 target–treatment means, keeping the two orders together. The same eight targets and four competitors recur across those groups. The interval describes this resampling scheme and leaves considerable uncertainty about new products.

As in the first comparison, the polluted packet gave the target five extra reviews. The [retrieval experiment](retrieval_pipeline_note.md) held the number shown per product fixed.
