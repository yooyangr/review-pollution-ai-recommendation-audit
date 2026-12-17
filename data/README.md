# Data and sample construction

I used two categories from the McAuley Lab's [Amazon Reviews 2023](https://amazon-reviews-2023.github.io/) dataset at UC San Diego. The original ranking and model experiments used Subscription Boxes. I added Gift Cards to check whether the same filter settings would preserve as much evidence in a second category.

| Category | Source review rows | Metadata rows | Sampled product families | Sampled review rows |
| --- | ---: | ---: | ---: | ---: |
| Subscription Boxes | 16,216 | 641 | 60 | 1,154 |
| Gift Cards | 152,410 | 1,137 | 60 | 1,166 |

Both preparation scripts group reviews by `parent_asin`. A product in the original tables therefore represents a family that may include several listings. The scripts keep texts of 15 to 2,000 characters, inclusive, and require at least eight such rows per family. They keep the first metadata record per eligible family, require a title longer than three characters, then take the 60 families with the largest metadata rating counts. The source family identifier breaks ties in ascending order. Each family contributes up to 20 randomly sampled rows using seed 6323. This design favors frequently rated products.

The private review tables contain text, ratings, helpful votes and purchase verification flags. The historical review key is a truncated hash of the masked family label, reviewer identifier and timestamp. The tables omit the original child listing identifier. The 1,154 Subscription Boxes rows have 1,151 distinct historical keys, and the 1,166 Gift Cards rows have 1,165. Each repeated key has identical values in all retained columns. The historical analyses keep these rows. Both [Subscription Boxes](processed/catalog_summary.csv) and [Gift Cards](processed/gift_cards_catalog_summary.csv) have public catalog summaries with masked labels, average ratings and rating counts. The term *clean* describes the source evidence before the experiment adds synthetic reviews. The dataset does not establish which reports are accurate.

## Extending the sample to other families

To check whether filtering preserved evidence for different shopping needs, I went back to the same source files. I kept the original families on the development side, collapsed repeated text within each family and removed shared normalized wording from development. After requiring at least eight remaining reviews, I had 103,632 reviews from 289 development families and 25,000 from 511 held-out families. The [data audit](../docs/retention_data_audit.md) follows the exclusions and the [sample table](../results/retention/samples.csv) gives the counts by category. The earlier sample overlaps development and is reported separately.

## Recreating the historical samples

Run the following commands from the repository root in a fresh copy. The downloaders skip existing files in `data/raw/`. Preparation rewrites the corresponding private tables and public summaries under `data/processed/`.

```bash
python analysis/download_data.py
python analysis/prepare_data.py
python analysis/download_second_category.py
python analysis/prepare_second_category.py
```

The [dataset repository](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023) hosts the category files. Keep raw data, private tables, evidence packets and individual model responses out of Git. Follow the source dataset's terms and cite the work requested in the [dataset documentation](https://amazon-reviews-2023.github.io/#citation).

Hou, Y., Li, J., Fu, X., He, Z., Yan, A., Chen, X., & McAuley, J. (2024). [Bridging Language and Items for Retrieval and Recommendation: Benchmarking LLMs as Semantic Encoders](https://arxiv.org/abs/2403.03952). arXiv:2403.03952.
