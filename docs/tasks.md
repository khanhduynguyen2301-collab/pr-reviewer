# Tasks

Do one task at a time. Tick it only when its check passes. Finish a stage before starting the next.

Do every task on its own branch, and open a PR.

At the end of each stage, write half a page in `docs/decisions/`.

## Stage 1: a first review in the terminal

- [x] Create the public GitHub repo. Check: `.env` is ignored by Git
- [x] Write down the free daily and per-minute limits for each model, from AI Studio. Check: they are in the model table in `architecture.md`
- [ ] Read `reviewer/llm.py`. Check: you can explain every line
- [ ] Run `python first_eval.py`. Check: bugs found out of 5, and false alarms out of 5, are written down
- [ ] Write `reviewer/github.py` to fetch a real public PR by link. Check: it handles more than one page of files
- [ ] Review that PR. Check: `python review.py <PR link>` prints a review

## Stage 2: the agent

- [ ] Switch to Flash-Lite, and make `generate()` return tool calls. Check: one real tool call works
- [ ] Download the code at the PR's commit into `workspace/`. Nothing in it is run
- [ ] Write `read_file`. Check: tests for a normal file, a missing file, and `../../.env`
- [ ] Write `search_code`. Check: tests for matches, no matches, and too many matches
- [ ] Write the loop by hand. Check: a fake model that never submits stops at 10 steps
- [ ] Return findings through `submit_review`
- [ ] Write `check_findings()`. Check: a passing and a failing test for each check
- [ ] Run the tests in GitHub Actions. Check: green on GitHub

## Stage 3: a baseline score

- [ ] Test tool calling on Gemma 4 31B, with 10 short agent runs. Check: at least 9 of 10 make valid tool calls and submit. If not, stay on Flash-Lite
- [ ] Add Langfuse. Check: the review still works with a wrong Langfuse key
- [ ] Write 20 own cases: 10 with one bug, 10 clean. Check: they follow the split in `evaluation.md`
- [ ] Write `run_eval.py`. Check: it prints precision, recall, F0.5, F1, clean PR alarms, high-severity recall, calls and tokens
- [ ] Make `run_eval.py` stop at the daily limit and continue the next day. Check: a test with a fake limit stops, continues, and repeats no finished case
- [ ] Label 30 judge answers by hand. Check: the agreement is recorded
- [ ] Run two baselines on the own cases: Ruff only, and the stage 1 single prompt with only the diff. Check: both are in the results table, and the single prompt uses the same model as the agent
- [ ] Run the agent 3 times. Check: it is compared with the single prompt
- [ ] Read every failure, group them, and fix the biggest group
- [ ] Package the reviewer with Docker, and run the ReviewBench test set
- [ ] Run the 41 Python PRs. Check: F0.5, F1 on high-severity findings, and the judge's name are in `evaluation.md`

## Stage 4: use it on the PRs of this repo

- [ ] Write 5 attack cases with hidden instructions. Check: the agent passes all 5 before it can post
- [ ] Add write access to the token, for this repo only
- [ ] Skip `eval/cases/` when reviewing this repo, because those bugs are there on purpose. Check: a PR that adds a case gets no comment on it
- [ ] Post one review with `COMMENT`. Check: the comments are on the right lines
- [ ] Run it twice on the same commit. Check: it does not post twice
- [ ] Use it on the next 10 PRs of this repo that change Python code, and mark each comment useful or not

## Stage 5: better quality

- [ ] Grow the own cases to at least 40, with the same split. Then run the current agent on them again. Check: the new baseline is in the results table
- [ ] Add static analysis, new warnings only. Check: score before and after
- [ ] Add CI results. Check: score before and after
- [ ] Add the verifier. Check: score and calls before and after
- [ ] Compare 3 free models on the own cases, and choose one

## Stage 6: live

- [ ] Create a GitHub App with the smallest permissions
- [ ] Write the FastAPI webhook. Check: a wrong signature is refused
- [ ] Add the Redis queue and worker. Check: a crash in the worker does not lose the job
- [ ] Save reviews and feedback in PostgreSQL
- [ ] Add a daily call limit, in total and per repo
- [ ] Decide where to host for $0 (see `questions.md`). Then set a budget alert, and deploy
- [ ] Add logs and one alert
- [ ] Ask 3 developers to install it on public repos

## Stage 7: experiments, one at a time

Measure each one with the same eval. Keep it only if the score improves enough.

- [ ] Rebuild the pipeline in LangGraph. Check: same or better score
- [ ] Memory from closed PRs
- [ ] RAG on repo docs with Ollama and ChromaDB, by hand and then in Haystack
- [ ] `run_test` in a sandbox, own repos only
- [ ] Specialists: bugs, security and tests
- [ ] A small open model as the verifier: fine-tuning first, then RL
