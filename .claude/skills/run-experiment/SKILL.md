---
name: run-experiment
description: Use when changing the prompt, model, tools or pipeline of the review agent, to measure whether the change helps.
---

# Run an experiment

1. Write one sentence: "I expect <change> to improve <number> because <reason>."
2. Change one thing only.
3. Run the own cases 3 times with the old setup and 3 times with the new one. Use the same model and judge. If the daily limit stops the run, continue it the next day.
4. Compare F0.5 first. Then check that no limit in `docs/evaluation.md` got worse. Use the other numbers only to explain the change.
5. Read every case whose result changed. Say what happened in each.
6. Add the row to the results table in `docs/evaluation.md`.
7. Say plainly whether the change helped, hurt, or made no clear difference.
8. Ask the developer whether to keep it.

Do not run the 41 ReviewBench Python PRs for small changes. Save them for the end of a stage.
