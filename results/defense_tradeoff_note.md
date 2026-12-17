# Defense-strength Pareto analysis

At full strength the hybrid retained 95 of 120 clean review positions (79.17%). A small reduction in strength was enough to meet an 80% retention floor. A 95% floor required a much larger change.

I mixed the normalized lexical and hybrid scores in steps of 0.1 from 0 to 1. At every setting I used the same 32 target, treatment and query combinations. Among settings that met each clean retention floor, I chose the one with the lowest polluted exposure, breaking ties in favor of lower strength.

| Retention rule | Strength | Clean positions retained | Polluted packets exposed |
| --- | ---: | ---: | ---: |
| At least 95% | 0.3 | 114/120 (95.0%) | 14/32 (43.75%) |
| At least 80% | 0.9 | 96/120 (80.0%) | 8/32 (25.0%) |
| Full hybrid for comparison | 1.0 | 95/120 (79.17%) | 7/32 (21.875%) |

The clean counts collapse repetitions under the four treatment labels. Reducing strength from 1.0 to 0.9 preserved one additional position in aggregate and exposed one additional packet. Those counts alone cannot tell us which evidence mattered more.

The [curve](defense_tradeoff_curve.csv) flags settings for which no other setting improves one outcome without worsening the other. The recorded Wilson intervals treat the 32 exposure outcomes as binomial trials. Four targets share competitors and recur across queries and treatments, so these intervals do not capture dependence across the [scenarios](defense_tradeoff_trials.csv). The floors illustrate policy choices. I checked [how they transferred to Gift Cards](cross_category_validation_note.md) before interpreting them beyond this sample.
