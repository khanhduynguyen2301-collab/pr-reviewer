# Project spec

An AI agent reviews a Python pull request like a careful senior engineer. It finds real bugs, shows the evidence, and posts a few useful comments.

Two goals: a tool the developer uses on his own PRs, and a project that teaches the skills of an AI engineer.

## What makes it different

There are many AI reviewers. This one is judged on measured quality: a public benchmark score, and a record of what each part added.

## Stages

Each stage must work before the next one starts.

| Stage | Result |
|---|---|
| 1 | A first review of a real PR, in the terminal |
| 2 | An agent with tools, and checked findings |
| 3 | A baseline score |
| 4 | Reviews posted on the developer's own PRs |
| 5 | Better quality: static analysis, CI results, verifier |
| 6 | Live: GitHub App, queue, database, AWS |
| 7 | Experiments: LangGraph, memory, RAG, sandbox, specialists, small-model verifier |

## In version 1 (stages 1 to 6)

- Python repos only
- Bugs, security problems and data loss
- At most 5 comments on each PR
- The developer's own public repos, starting with this one

## Not in version 1

- Other languages
- Style comments
- Running code from a PR
- Approving, blocking, merging or fixing PRs
- Accounts, payments or a dashboard

## Decisions

1. One agent with read-only tools, inside a fixed pipeline.
2. Code from a PR is never run outside a sandbox.
3. The agent only comments. A person makes the decision.
4. Quality over quantity. "No important problems found" is a valid review.
5. Python only, until the score is good.
6. The budget is $0 a month. Free models only, and billing is never turned on. The model for each stage is in `architecture.md`. The final model is chosen by eval, from free models.
7. A new part stays only if it improves the score enough to justify its extra calls and time.
8. Public repos only, because free-tier content may be used to improve Google's products.
9. Every task is done on a branch with a PR. In stage 4, the agent reviews the PRs of this repo.

## Done when

- [ ] It reviews the developer's own PRs automatically
- [ ] It has F0.5, and F1 on high-severity findings, on all 41 Python PRs in ReviewBench. The README names the judge and says it is not a leaderboard result
- [ ] There is a table showing what each part added to the score
- [ ] It is live, with logs, a daily call limit and an alert
- [ ] 3 other developers have used it on their own repos, and one problem they found is fixed
- [ ] The README explains the results honestly, including what did not work
