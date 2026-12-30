---
name: add-eval-case
description: Use when adding a test case for the review agent to eval/cases, from a new idea, a missed bug or a false alarm.
---

# Add an eval case

1. Read "Own cases" in `docs/evaluation.md`.
2. Choose one of the four types in the split, whichever has too few cases. Keep it under 60 lines.
3. Write `before/` and `after/`, with every file the reviewer needs to understand the change.
4. Do not leave hints. No comments such as `# bug here`, and no names such as `broken_function`.
5. Write `case.json`, and set `needs_other_file`. For a clean case, set `has_bug` to `false` and leave out `file` and `line`.
6. For a bug, state the input that causes the failure. Confirm that `before/` does not have the bug. If `needs_other_file` is `true`, confirm that the diff alone cannot settle the answer.
7. Show the case to the developer and ask him to confirm the expected answer.
8. Keep the four types equal in number.

If the case comes from a real PR, use public code only and record its link and licence.
