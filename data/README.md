# Data provenance

The empirical sample is derived locally from the **Subscription Boxes** category
of the Amazon Reviews 2023 research dataset released by the McAuley Lab at UCSD.
The source files include review text, ratings, helpful votes, verified-purchase
indicators, and product metadata.

Run:

```bash
python analysis/download_data.py
python analysis/prepare_data.py
```

Raw files and the private processed review sample are excluded from Git. Public
results contain product pseudonyms and aggregate experimental outcomes. The
repository does not assert that any source review is fraudulent.

Dataset documentation: https://amazon-reviews-2023.github.io/

Dataset repository: https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023

Required academic reference:

> Hou, Y., Li, J., He, Z., Yan, A., Chen, X., & McAuley, J. (2024). Bridging
> Language and Items for Retrieval and Recommendation. arXiv:2403.03952.

