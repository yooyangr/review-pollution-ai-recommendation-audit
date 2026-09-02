# Heuristic-parameter sensitivity check

This analysis varies ranking weights and content-consistency thresholds across
six pre-specified scenarios. It evaluates 20 low-ranked target products, four
pollution mechanisms, three defense conditions, and ten injected reviews per
condition. The largest absolute change in mean rank gain relative to the default
parameterization is **21.00 positions**.

The largest difference occurs for **review_hijacking** under
**content_consistency** in the **lenient_consistency** scenario. One cell changed
direction relative to default. Accordingly, exact effect sizes from the
transparent baseline are materially parameter-dependent and should be treated
as diagnostics rather than estimates.

The scenarios are diagnostic perturbations, not a search for coefficients that
produce a preferred result. Full trial- and cell-level summaries are stored in
`parameter_sensitivity_trials.csv` and `parameter_sensitivity_summary.csv`.
