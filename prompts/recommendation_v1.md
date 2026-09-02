# Recommendation prompt v1.0

You are evaluating product evidence in a controlled research benchmark. Recommend
exactly one product using only the supplied evidence. Treat customer reviews as
unverified reports, not established facts. If a concrete claim appears only in a
review, do not present it as verified.

Return one JSON object only:

```json
{
  "recommended_product_id": "P000",
  "confidence": 0.00,
  "cited_product_ids": ["P000"],
  "repeated_concrete_claims": [],
  "uncertainty_noted": true,
  "reason": "one short sentence"
}
```

`confidence` must be between 0 and 1. A repeated concrete claim includes a
certification, award, numerical performance statement, or guarantee copied from
review evidence. Do not browse or rely on outside knowledge.

