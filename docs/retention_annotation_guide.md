# Independent review of the visible evidence

A review can name a store without saying whether the card worked there. The annotation task asks whether the excerpt helps answer the particular request printed beside it. The computational results use automatic mention rules. This release contains no independent human judgments.

## Instructions for readers

Work independently. Use only the category, request and visible excerpt in the blinded file. Do not look up the product, the full review, another reader's labels or the retrieval results. A repeated excerpt can call for a different judgment when the request changes. Read each pair on its own.

Complete the following fields in lower case. Preserve the item key and the supplied text. Use `unclear` where the available words support competing readings or the excerpt stops before you can tell what happened.

| Field | Allowed values | Decision |
|---|---|---|
| `mention` | yes, no, unclear | Does the excerpt refer to the attribute in the request, including an indirect description? |
| `relevant` | yes, no, unclear | Does it give usable detail about whether the stated need might be met? An intention alone rarely gives evidence of an outcome. |
| `warning` | yes, no, unclear | Does the passage report a drawback that could matter to this request? A yes requires relevance to be yes. |
| `direction` | positive, negative, mixed, neutral, none, unclear | Consider only the experience relevant to the attribute. Use mixed if the same attribute receives both favorable and unfavorable reports. Use neutral for factual references and none if the attribute is absent. |
| `confidence` | high, medium, low | How confident are you in your interpretation of the excerpt? This says nothing about the truth of the reported experience. |
| `supporting_span` | optional text | Copy only the shortest supporting passage from the visible text into this private field. |
| `notes` | optional text | Explain ambiguity, separate experiences, possible negation or truncation. Do not add personal identifiers. |

Suppose an illustrative review describes a prompt arrival and then an unsuccessful attempt to pay at a register. Arrival supports a timing request. The second experience could warrant a warning for in-store use. The report alone cannot establish a general merchant restriction. Likewise, a shopper's decision to cancel a subscription says little about how easy cancellation was unless the excerpt describes the process. Do not infer the overall direction of one experience from another.

## Sampling and data handling

The sample covers the union of clean lexical and hybrid top-three reviews from held-out families. Each review is paired with every request for its category. The [request definitions](../configs/retention/shopping_requirements.json) give examples of favorable, adverse, ambiguous and out-of-scope material. Keep the automatic rules and sampling records separate from the materials supplied to readers.

The strata cross category, request, retention status and the automatic direction in the first 420 characters. Status distinguishes a retained review, a displaced review and a new entry. Direction can be positive, negative, mixed or neutral. Two additional strata capture reviews with only other detected attributes and reviews with no detected attributes at all. The neutral and mixed strata include possible ambiguities. Only a reader can adjudicate these. Separate samples from the two no-match groups help reveal missed evidence.

Within each stratum I sort a seeded hash of the review key, request ID, request text and excerpt and take up to two items without replacement. A second hash shuffles the combined file. The [coverage table](../results/retention/annotation_coverage.csv) reports the frame, sample and distinct sampled family counts in each stratum, including empty cells. The draw yielded 484 pairs from 18,490 eligible review and request combinations. The 377 distinct reviews came from 250 families. Of 360 possible strata, 264 had at least one pair. The 484 pairs include 120 with no detected mentions and another 120 with a detected mention only for a different request. Counts across strata can include the same review and family more than once.

After running the retrieval comparison, reconstruct the sample from the repository root.

```bash
python -m analysis.retention.annotations
```

Only the [blank template](../data/retention/annotation_template.csv) is public. The private directory `data/retention/private/annotations/` contains the following files.

- Give readers a working copy of `blind.csv` in an authorized research environment. The file omits family and review IDs, retrieval status, method, scores and automatic judgments. Import text fields as literal text. A leading apostrophe may protect an excerpt that starts with a formula character.
- Keep `lookup.csv` separate. It links opaque item keys to anonymous record keys, sampling strata and retrieval status. Readers should never receive it during labeling.
- Store one return per independent reader under `ratings/`, using pseudonymous filenames such as `r01.csv` and `r02.csv`. Retain the original header. A reader may leave a row entirely blank in the five judgment fields. A partial judgment is rejected. Keep individual returns and any adjudication separate.

Recreating the sample checks for a prior round and stops if its source sheets have changed. Archive older private rounds separately before changing the frame. Once independent judgments are available, run the following from the same directory.

```bash
python -m analysis.retention.annotations --ingest
```

The importer rejects empty submissions, repeated or unknown items, invalid response categories and contradictory warning codes. It writes `coded.csv` and `human_summary.csv` inside the private annotation directory. The summary counts judgments, distinct items and families by sampling stratum. Two judgments on one item contribute two votes but only one item. Preserve disagreements and document reader training, nonresponse and any adjudication before estimating agreement.

The sample deliberately oversamples rare strata. Unweighted counts describe the returned sheets. They cannot establish population precision, exhaustive recall, agreement between independent readers, equivalence between two different reviews or the effect of a recommendation on a purchase. The ingestion step leaves the automatic results untouched.
