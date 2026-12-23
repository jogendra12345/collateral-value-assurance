---
name: estimate
description: Before building a feature, list its tasks, size it S/M/L on task count, risk and newness, predict a time range from this project's real history, and record the start time in docs/plan/estimates.csv.
disable-model-invocation: true
user-invocable: false
argument-hint: <requirement IDs and short name, e.g. FR-4-0 to FR-4-3 benchmark peer set>
---
Feature: $ARGUMENTS

Do not start building. Only change docs/plan/estimates.csv.

1. Read the product requirements document named in CLAUDE.md for these requirement IDs (only those sections), and docs/plan/estimates.csv.
2. List the tasks needed for this feature in plain words, one line each (include tests as a task). Then size it:
   a. Size: S = 1-2 tasks, M = 3-5, L = 6 or more.
   b. Risk: would a mistake be costly (security, money, personal data, or losing/changing stored data)? If yes, move up one size.
   c. Newness: is anything new to this project (new library, outside service, new kind of data, device feature, or first feature of its kind)? If yes, move up one size.
   Show the task list and your yes/no for b and c, each with a one-line reason.
   If the result is L, do not record it: propose how to split the feature and STOP.
   If the feature already has 2 or fewer tasks, it cannot be split further: record it as L and write "unsplittable: risk + new" in notes.
   If I correct the list or a yes/no, redo the size before continuing.
3. Predict a range from finished rows (actual_min filled) of the same size:
   - 3 or more: predicted range = lowest to highest actual_min of those rows.
   - 1 or 2: predicted range = their lowest x 0.7 to their highest x 1.5, labelled LOW DATA.
   - none: write "no history yet" and leave the range empty.
   Do not give your own minute estimate.
4. Get the current time by running a shell command (for example: date). Use it as the start time. Get my initials by running `git config user.initials`; if it is empty, STOP and ask me to set it (`git config user.initials XX`).
5. Append one row: next ID for my initials (F-<initials>-001, F-<initials>-002 ..., one after the highest existing F-<initials>- row), person (my initials), feature, size, number of tasks, risk (yes/no), new (yes/no), predicted_low, predicted_high, start. In notes, write the task list separated by " | ". Leave end, actual_min and in_range empty.
6. Show me the row and STOP.