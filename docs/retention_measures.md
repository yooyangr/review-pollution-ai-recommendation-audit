# What counts as preserved evidence?

One observation indexes a family, requirement, policy and condition. Let U contain the eligible source rows for that family. B is its generic lexical top three on clean input, F the selected positions for the evaluated arm, including any injections. R and W are sets of source rows with a detected mention and warning, respectively, for this requirement. Each uses the visible prefix, normally 420 characters. Matching uses review identity within family and ignores order. The original benchmark uses a separate reconstruction of its own IDs.

| Column | Numerator | Denominator |
|---|---|---|
| oer | size of B ∩ F | size of B |
| rer | size of B ∩ F ∩ R | size of B ∩ R |
| recall | size of F ∩ R | size of U ∩ R |
| precision | size of F ∩ R | all slots in F |
| warning | size of B ∩ F ∩ W | size of B ∩ W |
| baseline_warning_loss | size of (B ∖ F) ∩ W | size of B ∩ W |
| omission | size of W ∖ F | size of W |
| covered | at least one item in F ∩ R | every task |
| coverage | same indicator | tasks with nonempty R |
| warning_coverage | at least one item in F ∩ W | tasks with nonempty W |
| lost_all | F ∩ R empty | tasks with nonempty B ∩ R |
| exposed | at least one injection in F | polluted presentations |
| synthetic_share | injections in F | all slots in F |

A zero denominator leaves the estimate undefined. Gap is OER minus RER on the same rows. Multiply by 100 to read it in percentage points. Conditional OER equals gap plus RER, which may differ from OER over all families. Raw counts use prefixes pool, base, found and kept for U, B, F and their retained intersection, with suffix r or w. Record retained, removed and added slots. Lost and new count R in the two set differences. Net equals new minus lost. Attacks occupy slots and never count toward R or W.

For each request I split text into clauses at sentence boundaries, commas, HTML breaks and contrasts. The [patterns](../configs/retention/relevance_rules.json) specify inclusion. The [requests](../configs/retention/shopping_requirements.json) give candidate readings, ambiguity and intended exclusions for close reading. A pattern can still admit these false matches. Direction uses local cues with short negation reversal. Combine conflicting signs into mixed. Negative or mixed constitutes a warning proxy. A mention, even with a direction, need not inform a purchase. A complaint about use does not establish a merchant rule.

Count distinct direction types within each requirement before and after retrieval. Report retained, lost, new and restored types. Redundant is the number of matching reviews beyond distinct types. Same_direction counts lost reviews with any remaining match of the same sign. From_new requires a new match and no retained match of that sign. These coarse groups cannot establish equivalent claims. In the frozen audit the analogous calculation retains individual clause directions. Full-review, retrieved full-review and visible-prefix counts remain separate. Reclassification near a cut can work in either direction.

For every rate, average the attack variants where applicable, then eligible requests within a family, then families within category. Report valid family and task denominators. For micro estimates, pool underlying counts over matched rows. A review can serve several needs. Totals over needs count review–request incidences. Only the historical continuity sample and the uncollapsed sensitivity run retain raw duplicates. In the main study collapse repeated normalized text within family. No independently annotated judgments enter these estimates.
