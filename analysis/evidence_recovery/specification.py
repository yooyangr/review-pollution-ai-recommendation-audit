"""Analysis choices set before computing the evaluation contrasts."""

SPECIFICATION = {
    "title": "Can a shopper's request recover evidence that retrieval missed?",
    "baseline": "5eca1db17be64866be4ac68f62ec7c518e4584be",
    "scope": "Retrospective exploratory extension on previously examined evaluation families. No human judgments or shopper outcomes.",
    "data": "Amazon Reviews 2023. Use frozen within-family deduplication, historical and seeded development exclusions, and the published test partition only. No resplitting, parameter tuning, training, annotation or external model.",
    "seed": 6323,
    "eligibility": {
        "min_reviews": 8,
        "categories": [
            "subscription_boxes",
            "gift_cards"
        ],
        "requests_per_family": 10,
        "slots": 3,
        "visible_characters": 420,
        "complete_screen": 2000,
        "exclusions": "Undefined if denominator zero. Retention requires an original mention. Warning loss requires an original warning. Specificity requires a visible source match, warning coverage a visible source warning. No synthetic record supplies evidence. Keep all eligible families for flow and unconditional exposure."
    },
    "outcomes": {
        "replacement": "Among initially covered pairs, primary final loss A-B, observed vs uniform retention without replacement conditional on observed incoming reviews. Report positive as more loss. A-C and A-D secondary. Keep r originals and d=3-r incoming. Exact P,Q hypergeometric no-hit probabilities. A=ST, B=PT, C=SQ, D=PQ. No additive interpretation of A-B and A-C.",
        "replacement_diagnostics": "Original loss, joint and conditional recovery, final coverage, direction sets, distinct review identity, warnings, r=0..3, partial turnover, baseline and pool multiplicities (pool 3+), requirement, category, support 8-14/15-49/50+, mean length <=100/<=250/>250, baseline warning, previously noted Gift Cards subgroup with r=2.",
        "flow": "All pairs by category, requirement and pooled counts. Separately measure full and prefix. Partition A unavailable, B both miss, C final loss, D new coverage, E retained hit, F entirely replaced. Missing given available B+C, omission shares B/(B+C), C/(B+C). Record direction changes and both boundary crossings. Accounting only.",
        "specificity": "Primary clean original-worded hybrid matched coverage minus mean of all nine other requests within target on visible support. Replicate with lexical, both paraphrased arms and generic comparator. Fixed B,C groups for recovery, E+F and D for subsequent loss. Generic status fixed when changing queries. Also compare with own policy generic and report matrices, warnings and net gains including losses.",
        "exposure": "Original four five-record interventions separately and equally averaged, no random exposure arm. Compare each policy, wording and query arm to corresponding clean packet. Report any injection and slot share, coverage and clean losses, warnings and matched vs mismatched. All-target exposure equality across the two balanced request arms is mechanical."
    },
    "sensitivity": {
        "window": [
            200,
            420,
            2000
        ],
        "depth_420_minimum_10": [
            1,
            3,
            5,
            10
        ],
        "rules": [
            "visible",
            "short",
            "full",
            "broad",
            "no_shared_terms",
            "no_shared_terms_except_stems"
        ],
        "shared": "Exclude matching clauses that share original target request words after removing stopwords and category terms, including for paraphrase queries. Second exclusion exempts i, need, want. Evaluate rule-specific and common supports. Rank without labels.",
        "length": "Closest absolute difference in number of distinct added non-stopwords via request_words, among the nine alternatives in the same wording. Average ties."
    },
    "inference": {
        "unit": "Parent product family. Average eligible target differences within family, then weight families equally within each category. Also report pooled counts separately.",
        "draws": 4000,
        "method": "NumPy default_rng(6323), sample sorted category families with replacement using common indices, ignore undefined entries within draws. Pointwise percentile 2.5 and 97.5. No intervals under 20 contributing families. No multiplicity or causal claims.",
        "conditional": "For joint recovery relative to original loss, also distinguish pooled expected recovered / lost from family averages of within-family conditional ratios."
    },
    "validation": {
        "baseline": "Published targets only as checks. Reconstruct packets, compare panels and memberships. Independently reaggregate claims and membership and independently recompute query coverage from ranks.",
        "simulation": "20,000 paired draws per family shared across requirements. Seed from SHA-256 of 6323|category|family (first eight bytes, big endian). Tolerance 0.025 absolute per probability. Enumerate small pools up to 12 reviews. Exact expectations primary.",
        "repeat": "Two independent fresh full directories, compare deterministic outputs by SHA-256. Only timing logs may vary."
    }
}