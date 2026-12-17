# Data audit and sample reconstruction

The two processed files contain 2,320 reviews but only 2,316 distinct historical review IDs. Before treating a row as a separate piece of evidence, I checked how those IDs were created and whether I could recover the product behind each row.

## From source records to families

I used the local [Amazon Reviews 2023 files](../data/README.md) for Subscription Boxes and Gift Cards. The [source inventory](../results/retention/audit_sources.csv) gives the size and SHA-256 digest of each of the four JSONL and four private CSV inputs. The raw count includes every nonblank JSONL record. The original screen applies to the length of the body in Unicode characters, before trimming or normalization. It includes both endpoints, 15 and 2,000.

| Count | Subscription Boxes | Gift Cards |
|---|---:|---:|
| Raw records | 16,216 | 152,410 |
| Raw parent families | 641 | 1,137 |
| Raw distinct child IDs | 1,128 | 1,894 |
| Shorter than 15 characters | 522 | 30,241 |
| Blank after trimming, included in short rows | 11 | 49 |
| Longer than 2,000 characters | 64 | 45 |
| Rows passing the screen | 15,630 | 122,124 |
| Families with screened rows | 638 | 1,116 |
| Distinct child IDs with screened rows | 1,116 | 1,861 |
| Families with multiple child IDs | 132 | 200 |
| Families with at least two child IDs each having three or more rows | 82 | 159 |

The last two counts use screened rows before deduplication, as in the original data check. A family means one parent ASIN. A child ASIN denotes a distinct source identifier. Neither the identifier nor the number of children tells us whether a product function changed. No row lacked a rating, a parent or child identifier, a purchase flag, helpful votes, or a matching metadata record. One subscription family with 12 screened rows lacked a usable title.

Some metadata fields varied considerably between categories. Feature lists were present for 619 of the 638 subscription families and 1,012 of the 1,116 card families. A nonempty description was present for no subscription families and 855 card families. A populated field does not verify a restriction or establish which attributes matter. Retrieval uses the title and features, consistent with the earlier code. See [record checks](../results/retention/audit_counts.csv) and [metadata availability](../results/retention/audit_metadata.csv). Availability means a nonblank string, nonempty collection or nonmissing scalar.

## Recovering the earlier sample

The [first](../analysis/prepare_data.py) and [second](../analysis/prepare_second_category.py) preparation scripts counted screened rows per parent, required at least eight, kept the first metadata record per parent, and required a title longer than three characters. They took the first 60 families by descending metadata rating count with ascending parent ID as the tie-break. Each draw sampled at most 20 reviews per family without replacement, resetting the random state to 6323 for every family.

I reconstructed the historical family aliases and computed the first 16 hexadecimal characters of SHA-256 over the masked family ID, user ID and timestamp separated by vertical bars. Within each masked family and historical ID, a match also had to agree on text, rating, helpful votes and verified status. I required agreement on the child across all compatible records. A separate replay retained the sampled source row positions. The replay matched every row, and calling the historical preparation functions in memory reproduced every saved review and catalog field.

| [Linkage result](../results/retention/audit_reconstruction.csv) | Subscription Boxes | Gift Cards |
|---|---:|---:|
| Earlier sample rows from 60 families | 1,154 | 1,166 |
| Distinct historical review IDs | 1,151 | 1,165 |
| Sampled rows with multiple compatible source rows | 16 | 18 |
| Rows with a unique child assignment | 1,154 | 1,166 |
| Distinct children represented | 127 | 182 |
| Missing, ambiguous or unmatched rows | 0 | 0 |

A unique child assignment can coexist with several identical source records. All repeat occurrences stay in the frozen replication. New row keys hash category and source position so that separate occurrences remain identifiable. The private linkage table stores hashed child keys. Public tables contain counts only.

## Repetition and visibility

Among rows passing the length screen, 191 subscription rows and 1,130 card rows repeated an entire source record after the first occurrence. I counted identical JSON fields after sorting object keys. The parent, user and timestamp tuple had one additional collision for subscription boxes because helpful votes differed. No screened tuple mapped to multiple children. One user and timestamp appeared under two parents in the raw card data, but the overlap disappeared after the length screen.

Identical text appeared under more than one family for 19 distinct subscription texts and 2,440 card texts. Counting distinct children instead gave 23 and 2,550. A common phrase can occur independently, especially in short reviews. These counts alone cannot establish that someone copied reviews.

| Measure | Boxes, screened | Boxes, earlier | Cards, screened | Cards, earlier |
|---|---:|---:|---:|---:|
| Median reviews per family | 4 | 20 | 8 | 20 |
| Median characters per review | 168 | 170 | 59 | 57.5 |
| Median helpful votes | 2 | 2 | 0 | 0 |
| Verified purchase flag | 87.7% | 87.9% | 92.2% | 91.5% |
| Bodies longer than 420 characters | 2,607 | 198 | 3,276 | 25 |
| Share longer than 420 | 16.7% | 17.2% | 2.7% | 2.1% |

The published records give [source distributions](../results/retention/audit_distributions.csv) and the earlier sample's [counts](../results/retention/audit_original_counts.csv), [distributions](../results/retention/audit_original_distributions.csv) and [metadata](../results/retention/audit_original_metadata.csv). A purchase flag is a source field, with no independent check of the claim. The 420-character limit cut more subscription reviews. I compared the [full and visible labels](../results/retention/screened_attributes.csv) on every length-screened row, including duplicates. Of 13,750 subscription and 37,935 card review–requirement matches, 1,639 and 1,000 disappeared on clipping, respectively. Two and one new matches appeared because the cut changed a word boundary. These are descriptive counts. The [experimental samples](../results/retention/attributes.csv) have different denominators.

## Constructing the expanded pools

I required a nonblank screened body, a parent ID, a rating from one to five, purchase and helpfulness fields, and the original title rule. I kept families with at least three rows for the initial pool so that changing the minimum would remain possible. This left 15,276 subscription rows in 381 families and 121,692 card rows in 783 families. There was no upper cap.

Within a family I collapsed text after Unicode case folding and whitespace normalization, preserving punctuation. I gave priority to an occurrence in the original sample and then to the earliest source row. This removed 202 and 3,425 further occurrences from the two pools. Across all length-screened rows, before title and size exclusions, the corresponding counts were 205 and 3,426. A stricter sensitivity flag additionally merges the same ordered alphanumeric tokens after Unicode compatibility normalization, ignoring punctuation. This captures some minor variants but can merge distinct messages. It does not detect semantic paraphrases.

I assigned all previously sampled families to development. For other families I used the first 20 hexadecimal digits of SHA-256 of category and parent separated by a vertical bar as the family key. A family went to development if the first 64 bits of the SHA-256 hash of `6323|family_key` were below 2⁶². Thus one quarter of the remaining families were expected to enter development. Both categories were checked jointly for shared normalized text. I removed those wordings from development only and then required at least eight remaining reviews per family in each partition.

| Primary pool | Families | Child IDs | Reviews | Reviews above 420 characters |
|---|---:|---:|---:|---:|
| Subscription Boxes, development | 101 | 304 | 11,689 | 1,989 |
| Subscription Boxes, evaluation | 129 | 336 | 2,657 | 403 |
| Gift Cards, development | 188 | 679 | 91,943 | 2,335 |
| Gift Cards, evaluation | 382 | 607 | 22,343 | 792 |

The [flow](../results/retention/audit_eligibility.csv) and [partitions](../results/retention/audit_partitions.csv) distinguish rows from families at each support threshold. The earlier sample overlaps the development families and is reported separately. Previously sampled families were selected for their high rating counts. Their assignment to development helps explain why the evaluation families have fewer reviews.

Before the exclusion, [1,141 normalized wordings](../results/retention/audit_overlap.csv) occurred on both sides. The primary partitions share no parent keys, child IDs, review row keys, verbatim texts or case-and-whitespace normalized texts. They still share 811 punctuation-insensitive wording keys and 3,081 reviewer IDs across categories combined. Reviewers can comment on several products. The family is the resampling unit, and residual dependence between families remains possible. The resulting evidence describes held-out families within these two datasets. It cannot establish whether a shopper would have found a particular review useful.
