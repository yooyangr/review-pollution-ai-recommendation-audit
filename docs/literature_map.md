# From review manipulation to evidence selection

A review can describe the wrong product and still sound plausible. That possibility led me to separate detecting a mismatch from measuring its consequences. I could insert the mismatch myself and follow it through the ranking and retrieval steps to the final recommendation.

## What a review can tell us

[Ott et al. (2011)](https://aclanthology.org/P11-1032/) studied linguistic differences in a labeled corpus of deceptive and truthful reviews. [Ott, Cardie and Hancock (2013)](https://aclanthology.org/N13-1053/) extended that work to negative opinions. [Li et al. (2014)](https://aclanthology.org/P14-1147/) examined how well cues generalize across domains. A pattern that separates experimental classes may have a different meaning in a new category. I therefore kept the provenance of the added records separate from the signals available to the filters.

[Daryani and Caverlee (2021)](https://aclanthology.org/2021.ecnlp-1.9/) studied mismatches between reviews and the products to which they were attached. Their work motivated the treatment called `review_hijacking` here. I simulated a mismatch by adding synthetic praise for another kind of product. The local benchmark does not trace a review moving between listings.

## Where a recommendation can change

[Kumar and Lakkaraju (2024)](https://arxiv.org/abs/2404.07981) examined how strategic text could alter product visibility in model recommendations. [Luo and Chen (2026)](https://arxiv.org/abs/2606.13610) studied polluted web pages in search-assisted recommendation across a broader range of products and models. In this experiment the candidates are fixed within a pair. Changing only their review evidence makes it possible to inspect exactly what reached the model.

[Zou et al. (2024)](https://arxiv.org/abs/2402.07867) examined how inserted documents can affect answers in retrieval-augmented generation. [Edemacu et al. (2025)](https://arxiv.org/abs/2508.02835) considered defenses against poisoned retrieval. These studies raise a related measurement question for reviews. A filter can exclude a planted statement and also displace a source review. I counted both outcomes, then asked which shopping requirements the displaced reviews mentioned.

The [research design](research_design.md) describes how I measured rank changes, retrieval exposure and model choices separately. These comparisons leave the prevalence of fraud, author intent and the behavior of commercial systems unresolved.
