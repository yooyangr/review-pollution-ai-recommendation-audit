# Defense-strength Pareto analysis

The robust retrieval score was swept from 0.0 (lexical baseline) to 1.0 (full
hybrid) in 0.1 increments. Each operating point uses the same 32 target–attack–query
scenarios.

## Illustrative operating points

- Conservative (at least 95% clean evidence retained): strength **0.3**,
  exposure **43.8%**, retention **95.0%**.
- Balanced (at least 80% clean evidence retained): strength **0.9**,
  exposure **25.0%**, retention **80.0%**.

These thresholds are policy examples, not universal optima. A platform with high
harm from manipulated recommendations may rationally choose a stronger point;
one prioritizing evidence diversity may choose a conservative point. Wilson
intervals show sampling uncertainty in exposure rates.
