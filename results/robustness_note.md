# Candidate-order robustness check

This extension evaluates 8 target products, four pollution strategies, and
2 deterministic candidate-order randomizations with Qwen2.5-1.5B-Instruct.
Clean and polluted packets within each of the **64 pairs** use
the same candidate order.

- Clean target selection: **0.0%**
- Polluted target selection: **1.6%**
- Paired change: **+1.6%**
- Target–attack cluster bootstrap 95% interval: **[+0.0%, +4.7%]**
- Structured-output parse success: **100.0%**
- Recommendations choosing the first displayed candidate: **29.7%**

The interval resamples target–attack clusters, keeping the 2 order
repetitions together. It remains a pilot uncertainty estimate rather than
confirmatory inference. Repeated orders reduce a known presentation confound,
but the model and product category still limit external validity.
