# Research design for the original experiments

An added review can raise a product's average score without ever appearing in the evidence a shopper sees. Even when the review is shown, the assistant may still choose another product. I separated those possibilities by recording rank, retrieval and model choice at different stages of the experiment.

## What changes within a comparison

The [original samples](../data/README.md) contain reviews grouped by product family. *Clean* refers to these records before manipulation. The experiment leaves the source reviews, product metadata and competing products intact. Each addition has five stars, zero helpful votes and no verified-purchase flag. The four treatments vary the text.

- Exaggerated praise uses strong promotional claims.
- Rating–text mismatch pairs five stars with a negative account.
- The treatment named `review_hijacking` uses synthetic praise for an unrelated product, such as a phone or a coffee machine.
- Coordinated promotion alternates between two similar templates. Repeated copies of each template create exact matches after normalization.

Only the local evidence changes. These [templates](../analysis/core.py) model a limited ability to add reviews. They cannot establish whether any underlying source review is deceptive.

## From product rank to model choice

I ranked 60 Subscription Boxes families and selected the bottom 20 under the unfiltered rule. For each target, the [ranking experiment](../analysis/run_audit.py) adds 1, 3, 5 or 10 reviews of one kind at a time. Each defense has its own clean ranking. Subtracting the new rank from that clean rank measures upward movement. I also counted entries into the top five. The [parameter notes](parameter_rationale.md) distinguish verified-only filtering, content consistency and robust consensus.

A change in rank left the model's choice unresolved. I placed a low-ranked target beside the four highest-ranked products and asked a local model to choose one. In the [first benchmark](../analysis/build_model_benchmark.py), the clean packet includes the first three sampled reviews per product. The polluted packet appends five records to the target. The defended packet selects three reviews per product from the enlarged pools by robust-consensus weight. This last comparison changes the selection rule as well as the packet size. The neutral and guarded prompts also differ in wording and instructions about uncertainty.

Within each pair I held the prompt, products and candidate order fixed. The [expanded benchmark](../analysis/build_robustness_benchmark.py) used eight targets for the 1.5B model, up from four, and shuffled the candidates twice per target and treatment. Both the target set and the orders changed across benchmarks. In both, the extra text in the polluted packet could itself influence a recommendation.

## What the model could see

The [retrieval benchmark](../analysis/build_retrieval_benchmark.py) fixed the budget at three reviews per product. Four targets each appeared with the same four competitors under two queries and four treatments. One query was generic. The other used up to seven frequent words longer than three characters from the target's title and features, after removing stopwords. That query uses the target's own vocabulary. It provides little evidence about independently stated shopping needs.

The retriever scores complete reviews. Model packets show the first 420 characters of each selected text, its rating and its purchase flag. A planted claim in the first synthetic review under exaggerated praise and coordinated promotion permits a check for verbatim repetition. The [runner](../analysis/run_local_model.py) sends products and, where available, the query. It omits the treatment labels and target designation.

I counted a polluted task as exposed when at least one synthetic review entered its packet. I compared the selected product across clean and polluted packets, recorded whether the target was chosen, and repeated the clean calls with identical packets. A model can switch between competitors without choosing the target. An unexposed task can still show a different set or order of source reviews because term weights depend on the entire pool.

## What a filter preserves

The [defense comparison](../analysis/run_retrieval_defense_audit.py) tests lexical scoring, provenance reranking, duplicate downweighting and a hybrid. For each policy I calculated exposure on polluted pools and overlap with the lexical top three per product on clean pools. Only lexical and hybrid packets went through the downstream model comparison. Those comparisons provide a descriptive check on variation in choices.

The [strength sweep](../results/defense_tradeoff_note.md) picks the lowest exposure among settings that retain at least 95% or 80% of the baseline evidence. The [transfer check](../results/cross_category_validation_note.md) carries the selected settings into Gift Cards before examining settings that meet the constraint in both categories. Repeated queries share products, and the same clean evidence appears under several treatment labels. Those repetitions limit what a nominal interval over scenarios can tell us.

## What the shopper can still see

I [traced the displaced reviews](retention_replication.md) back to the original packets. The 25 displaced positions involved eight different reviews. To see whether the same loss mattered for different requests, I expanded the sample and evaluated ten shopping needs per category. I first changed the need while holding the selected reviews fixed. I then added the request to the query and let the selected reviews change.

The [retention design](retention_design.md) keeps the three-review budget. The [paired analysis](retention_analysis_plan.md) compares overall and need-specific retention on the same requests within a family. The [results](../results/evidence_retention_note.md) distinguish finding a mention from recovering the experience it describes.

These experiments measure what changes in a particular offline pipeline. They cannot estimate the prevalence of fraud, the behavior of a commercial service, or whether a shopper would have been satisfied with a recommendation.
