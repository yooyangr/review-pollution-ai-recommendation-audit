# Literature map

This pilot connects opinion manipulation, review–product consistency, retrieval
poisoning, and downstream recommendation behavior. It does not treat linguistic
style as a ground-truth authenticity label.

## Deceptive opinion and review manipulation

- **Ott et al. (2011), [Finding Deceptive Opinion Spam by Any Stretch of the
  Imagination](https://aclanthology.org/P11-1032/).** Establishes a gold-standard
  deceptive-review corpus and shows that linguistic signals can separate its
  experimental classes. The present pilot does not assume those signals identify
  truth in naturally occurring reviews.
- **Ott, Cardie, & Hancock (2013), [Negative Deceptive Opinion
  Spam](https://aclanthology.org/N13-1053/).** Tests transfer across positive and
  negative deceptive-review settings, motivating caution about domain and label
  transfer.
- **Li et al. (2014), [Towards a General Rule for Identifying Deceptive Opinion
  Spam](https://aclanthology.org/P14-1147/).** Studies domain generalization in
  deceptive-opinion detection; relevant to the limits of category-specific
  thresholds.
- **Daryani & Caverlee (2021), [Identifying Hijacked
  Reviews](https://aclanthology.org/2021.ecnlp-1.9/).** Constructs synthetic
  review–product mismatches and evaluates product/review consistency models. It
  directly motivates the offline review-hijacking treatment used here.

## Recommendation and retrieval manipulation

- **Kumar & Lakkaraju (2024), [Manipulating Large Language Models to Increase
  Product Visibility](https://arxiv.org/abs/2404.07981).** Demonstrates that
  strategic text can change LLM product visibility. This pilot instead perturbs
  review evidence and separates retrieval exposure from downstream model choice.
- **Zou et al. (2024), [PoisonedRAG: Knowledge Corruption Attacks to
  Retrieval-Augmented Generation](https://arxiv.org/abs/2402.07867).** Formalizes
  injected-text attacks against retrieval-augmented generation and motivates
  treating the retrieval corpus as an attack surface.
- **Edemacu et al. (2025), [Defending Against Knowledge Poisoning Attacks During
  Retrieval-Augmented Generation](https://arxiv.org/abs/2508.02835).** Evaluates
  filtering defenses for poisoned retrieval, relevant to the exposure–retention
  trade-off measured in this repository.
- **Luo & Chen (2026), [One Polluted Page Is Enough: Evaluating Web Content
  Pollution in Generative Recommenders](https://arxiv.org/abs/2606.13610).**
  Evaluates polluted web evidence across a substantially broader set of models,
  products, and scenarios. Its scale makes clear that this repository is a small
  transparent pilot, not an alternative benchmark of comparable coverage.

## Position of this pilot

The contribution is methodological and limited: it provides an inspectable
offline pipeline for tracing controlled review pollution through ranking,
retrieval exposure, and small-model recommendation. It adds explicit
clean-evidence retention measures and parameter sensitivity checks. It does not
estimate real fraud prevalence, infer author intent, or quantify the
vulnerability of a deployed commercial system.
