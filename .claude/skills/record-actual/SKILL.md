---
name: record-actual
description: After a feature is merged, record its end time and actual minutes in docs/plan/estimates.csv and check whether it landed inside the predicted range.
disable-model-invocation: true
argument-hint: <feature ID, e.g. F-003>
---
Feature ID: $ARGUMENTS

Only change this feature's row in docs/plan/estimates.csv. Never change size, tasks, risk, new, predicted_low or predicted_high.

1. Find the row with this ID. If it has no start time, stop and tell me.
2. Get the current time by running a shell command (for example: date). Use it as the end time.
3. Work out the elapsed minutes between start and end. Show it, and ask me: "Were there breaks to subtract? Reply with the actual working minutes, or 'ok'."
4. STOP and wait for my answer.
5. Write end, actual_min (my number, or the elapsed minutes if I said ok), and in_range: yes if actual_min is between predicted_low and predicted_high, no if outside, n/a if there was no range. Add any note I give.
6. Show me the updated row.