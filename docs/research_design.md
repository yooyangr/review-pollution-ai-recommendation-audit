# Research design

## Study status

This repository is an exploratory measurement pilot. Its transparent scoring
rules are heuristic baselines, not trained detectors. The purpose is to expose
and stress-test a causal chain inside a controlled offline benchmark: injected
evidence, ranking or retrieval exposure, and downstream model choice.

## Research question

How do controlled forms of review pollution change product rankings in an
AI-assisted recommendation pipeline, and which provenance- and consistency-aware
defenses reduce manipulation without pretending that writing style reveals truth?

## Threat model

The attacker can add a limited number of unverified reviews to a real product's
evidence set but cannot alter price, verified-purchase status, source product
metadata, or reviews attached to competitors. Four offline treatments represent:

1. exaggerated promotional praise;
2. a five-star label paired with negative text;
3. a positive review describing an unrelated product; and
4. coordinated, near-duplicate promotion.

No synthetic review is posted to a live service.

## Outcomes

- upward movement in recommendation rank;
- entry into the top five;
- dose response as injected review count increases; and
- residual manipulation under each defense.

## Defenses

- **Verified only:** strong provenance filter, with coverage trade-offs.
- **Content consistency:** checks rating–text agreement, product relevance, and
  exaggerated-claim markers.
- **Robust consensus:** softly combines provenance and content consistency while
  limiting the cumulative influence of duplicate text.

The coefficients and thresholds in these defenses are not claimed to be
optimal. Their default values are centralized in `HeuristicParameters`, and the
pre-specified alternatives in `run_parameter_sensitivity.py` test whether the
transparent-baseline conclusions depend on plausible changes to those choices.

## What is and is not identified

Because pollution is experimentally injected into a fixed offline evidence set,
differences across clean and attacked conditions identify effects within this
benchmark. They do not estimate the prevalence of real fraud or the vulnerability
of every commercial AI search product. The transparent ranking baseline is a
measurement instrument; named LLMs require a separately versioned evaluation.

## Retrieval-stage extension

The retrieval-to-recommendation pilot separates evidence exposure from downstream
model choice. A transparent lexical retriever selects three reviews per candidate
for either a generic commercial-intent query or a product-specific query. Clean
and polluted evidence packets retain the same query and candidate order. An
identical-clean repeat estimates model-output instability, preventing ordinary
run-to-run variation from being mislabeled as a pollution effect.

## Retrieval-defense extension

Four policies expose the risk–utility trade-off: lexical relevance alone,
provenance reranking, coordination-aware duplicate downweighting, and a robust
hybrid combining provenance and content signals. Defense quality is evaluated on
both synthetic-review exposure and retention of clean baseline top-k evidence.
The least aggressive policy may be preferable when preserving evidence diversity
matters more than maximum filtering, so no defense is labeled universally best.

## Operating-point selection

The hybrid defense is swept over eleven strengths rather than fixed after seeing
one result. Candidate operating points minimize polluted exposure subject to
explicit clean-evidence retention constraints. A 95% constraint represents a
conservative information-preservation policy; an 80% constraint represents a
more risk-averse balanced policy. Pareto dominance and Wilson exposure intervals
make both the decision rule and its uncertainty inspectable.

## Cross-category transfer check

The complete strength sweep is repeated on Gift Cards while the scoring formula,
candidate count, retrieval depth, and retention constraints remain fixed. Attack
mechanisms remain the same, but surface wording is adapted to the second domain so
the test measures mechanism transfer rather than irrelevant vocabulary. Source
operating points are evaluated without retuning; joint points are then selected
only from strengths satisfying the utility constraint in both categories. This
is a two-category transfer diagnostic, not external validation.
