# Local-model extension

Under the [neutral prompt](../prompts/recommendation_naive_v1.md), Qwen2.5-1.5B-Instruct selected the target in **2 of 16 clean packets (12.5%)** and **4 of 16 polluted packets (25.0%)**. Both previous target selections persisted. The two additional selections came from exaggerated praise and synthetic praise for an unrelated product, one each.

I kept the candidate order fixed within each pair. Four targets appeared once under each of four treatments. Clean packets showed three reviews per product. The polluted version added five reviews to the target, so its share of the packet also grew. Under the [guarded prompt](../prompts/recommendation_v1.md) the model chose the target in 0 of 16 clean, 1 of 16 polluted (6.25%) and 0 of 16 defended packets. The defended condition selected three reviews per product by robust-consensus weight. It changed both the evidence and the length of the packet.

All 80 responses from the 1.5B model parsed and named a displayed candidate. None of the 16 neutral polluted responses repeated the planted claim verbatim. Eight of those packets included the claim. The check misses paraphrases and does not measure belief.

The [frozen benchmark](../analysis/build_model_benchmark.py) contains eight targets. The initial 1.5B records cover the first four. Qwen2.5-0.5B-Instruct covered all eight under the guarded prompt. Although 92 of its 96 responses parsed as JSON, 36 of those named the example identifier from the prompt. Only 56 of 96 responses named an available product. The original [trial table](model_audit_trials.csv) counts invalid responses as failures to select the target, which limits comparisons between model sizes.

The runs used Q4_K_M quantization and llama.cpp b10752 at temperature zero. The [model configuration](../configs/model_evaluation.json) sets the request label to the 0.5B model. The server determines which weights are loaded, and the runner's `--model-label` records a label separately. The original guarded records use `v1.0`, whereas the current runner logs the prompt filename. The historical [analysis script](../analysis/analyze_model_results.py) expects the older guarded label and can include later retrieval logs if they share the output directory. Use isolated first-benchmark outputs and check the label when reading the [summary](model_audit_summary.csv).

Two additional selections were enough to double the initial rate. I next [expanded the set of targets and repeated the candidate shuffles](robustness_note.md).
