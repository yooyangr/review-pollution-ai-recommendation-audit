# Results brief

## Scope

This controlled benchmark evaluates a transparent review-based recommendation
baseline. It does not claim to measure every commercial AI search system. The
pollution records are synthetic, labeled, and used only offline.

## Experiment

- 20 target products selected from the lower portion of the clean ranking
- 4 pollution strategies
- 4 pollution doses
- 4 defense conditions
- 1,280 total attack–defense trials

## Main diagnostic

At the largest pollution dose (10 injected reviews), the unprotected
baseline moved targeted products upward by an average of
**18.85 ranking positions** across attack types.
Under the robust-consensus defense, the corresponding mean movement was
**3.70 positions**.

A useful failure case also emerged. For coordinated promotion, the binary
content-consistency filter produced **31.40 positions** of mean
movement versus **29.10** with no defense. The templated
promotional reviews could satisfy simple consistency rules while some legitimate
evidence was removed. This illustrates why a single text filter can create false
confidence and why provenance plus coordination-aware weighting is preferable.

These results establish that the pipeline can measure manipulation and defense
trade-offs. They should not be generalized to a named LLM until the same frozen
evidence packets are evaluated with documented model versions and prompts.

## Interpretation boundary

Synthetic-review detection is not equivalent to determining truth. A review can
be genuine but mistaken, or machine-assisted but accurate. Defenses should combine
provenance, coordination patterns, product consistency, claim verification, and
uncertainty rather than relying on writing style alone.
