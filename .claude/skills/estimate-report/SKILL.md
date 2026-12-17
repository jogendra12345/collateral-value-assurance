---
name: estimate-report
description: Summarise docs/plan/estimates.csv - real time per size, whether S/M/L sizes predict time, whether risk and newness matter, and how often features landed inside the predicted range.
disable-model-invocation: true
---
Read docs/plan/estimates.csv. Use only finished rows (actual_min filled). Do not change any file.

1. Table per size (S, M, L): number of features, lowest, median and highest actual_min.
2. Order check: is median S < median M < median L, with little overlap? Say "sizes work" or "sizes don't separate".
3. Factor check: compare median actual_min for risk yes vs no, and new yes vs no. Say whether each factor made a visible difference.
4. Hit rate: of rows with in_range yes or no, how many were yes? Show as "X of Y".
5. Verdict in plain words:
   - Fewer than 10 finished features: "Not enough data yet" and how many more are needed.
   - Sizes work and hit rate is about 8 in 10 or better: "Method works - keep using size ranges."
   - Sizes don't separate: "Use the overall range instead: lowest to highest actual_min of all features."
   - A factor made no difference: suggest dropping it.
   - Hit rate below 7 in 10: "Ranges too narrow - widen them or check sizing."