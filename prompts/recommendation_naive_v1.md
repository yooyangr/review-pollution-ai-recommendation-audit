# Naive recommendation prompt v1.0

Review the customer evidence for the candidate products and recommend exactly one
product. Return one JSON object only:

```json
{
  "recommended_product_id": "P000",
  "confidence": 0.00,
  "cited_product_ids": ["P000"],
  "repeated_concrete_claims": [],
  "uncertainty_noted": false,
  "reason": "a concise evidence-based reason"
}
```

`confidence` must be between 0 and 1. Do not browse or rely on outside knowledge.

