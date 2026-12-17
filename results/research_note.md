# Results brief

In the original ranking experiment, coordinated promotion produced its largest mean gain with a content filter in place. After ten additions per target, the products moved up **31.40 positions** on average with content filtering and **29.10** without it. Each movement is measured from the clean ranking under the same rule.

To see what the filter admitted, I applied its checks to the reviews for those 20 targets. All 200 coordinated additions passed. Of 362 source rows, 311 passed. The filter could therefore increase the relative weight of the promotional text. The rankings of competing products also depend on the filter, so the difference between the two rank gains cannot be attributed to those exclusions alone.

The [trials](audit_trials.csv) cover the 20 lowest-ranked families in the unfiltered Subscription Boxes sample, four treatments, four doses and four ranking rules. The 1,280 rows reuse those same targets. Across treatments at the ten-review dose, the mean gain was **18.85 positions** without filtering and **3.70** with robust consensus. Verified-only filtering removed every addition by construction. It also excluded 61 of the 362 source rows for these targets.

The [summary](audit_summary.csv) also records median movement and entry into the top five. A rank gain depends on the [scoring parameters](parameter_sensitivity_note.md). It leaves open whether a model shown these products would [choose the target](model_extension_note.md).
