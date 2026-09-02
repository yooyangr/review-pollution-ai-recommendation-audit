# Cross-category threshold transfer check

The Subscription Boxes defense sweep was repeated on 60 Gift Card products and a
private sample of 1,166 reviews. The scoring formula, 0.0–1.0 strength grid,
candidate count, top-k depth, and 32-scenario design were held fixed. Attack
mechanisms were retained while wording was adapted to the Gift Card domain.

## Transfer test

- The source conservative strength 0.3 retained **91.7%**
  of Gift Card clean evidence, below its 95% constraint; exposure was **37.5%**.
- The source balanced strength 0.9 retained **78.3%**,
  below its 80% constraint; exposure was **25.0%**.
- Exposure curves correlated **0.83** across categories; retention curves correlated **0.96**.

## Joint operating points

- Joint conservative constraint (at least 95% retention in both): strength
  **0.1**, mean exposure **46.9%**.
- Joint balanced constraint (at least 80% retention in both): strength
  **0.7**, mean exposure **28.1%**.

The defense mechanism transfers directionally, but the source-category thresholds
do not satisfy the same evidence-retention constraints in Gift Cards. This is
evidence for category calibration, not a universal global threshold. Each curve
still contains only 32 scenarios, so correlation and operating points remain
descriptive.
