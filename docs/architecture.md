# Architecture

A fixed pipeline with one agent inside it. Python controls the order. The agent has freedom in one step only.

## Pipeline

```
Fetch the PR and a copy of the code          Python, GitHub API
    |
Static analysis and CI results (stage 5)     Python
    |
Prepare the context                          Python
    |
AGENT LOOP                                   model + read-only tools
    |
check_findings()                             Python, exact checks
    |
Verifier (stage 5)                           a fresh model call
    |
Post at most 5 comments (stage 4)            Python, GitHub API
```

The pipeline starts from a local copy of the repo and a diff. For a real PR, `github.py` gets them. For ReviewBench, the benchmark supplies them, because it blocks the GitHub API.

## Live system (stage 6)

```
GitHub -> webhook (FastAPI) -> Redis queue -> worker runs the pipeline -> GitHub
                                                 |
                                 PostgreSQL and Langfuse
```

The webhook checks GitHub's signature, saves a job and answers at once. A review can take a minute, so a separate worker does it.

## Code structure

```
pr-reviewer/
├── review.py               stage 1: python review.py <PR link>
├── first_eval.py           stage 1: ten quick runs
├── first_tool_call.py      stage 2: one real tool call, run by hand
├── reviewer/
│   ├── llm.py              stage 1: generate(), the only file that calls the model
│   ├── github.py           stage 1: fetch the PR, later post the review
│   ├── models.py           stage 2: Finding, PullRequest
│   ├── tools.py            stage 2: read_file, search_code
│   ├── agent.py            stage 2: the loop
│   ├── checks.py           stage 2: check_findings()
│   ├── pipeline.py         stage 2: runs all the steps in order
│   ├── prompts/review.md   stage 2: the system prompt
│   ├── static_analysis.py  stage 5
│   └── verifier.py         stage 5
├── tests/                  stage 2: pytest, never calls a real model
├── eval/                   stage 3: cases, run_eval.py, saved runs
├── app/                    stage 6: webhook.py, worker.py, db.py
└── workspace/              downloaded PR code, ignored by Git
```

Rules:

1. Only `llm.py` imports the model library, and only `github.py` calls GitHub.
2. `checks.py` and `tools.py` know nothing about AI.
3. The prompt has its own file, so Git shows what changed when a score moves.
4. `app/` only calls `pipeline.py`. The reviewer works the same in the terminal and on AWS.
5. Create a file when a task needs it, not before.

## Stack

| Area | Tools | From stage |
|---|---|---|
| Core | Python, pytest | 1 |
| Model | Free models through `generate()`, see Models | 1 |
| GitHub | REST API, through `httpx` | 1 |
| Tests on every push | GitHub Actions | 2 |
| Tracing | Langfuse | 3 |
| Eval | Own cases, ReviewBench, Docker | 3 |
| Static analysis | Ruff, a type checker, a security scanner | 5 |
| Backend | FastAPI, PostgreSQL, Redis | 6 |
| Hosting, only if it costs $0 | AWS: ECR, ECS Express Mode, RDS, Secrets Manager, CloudWatch | 6 |
| Orchestration | LangGraph | 7 |
| Knowledge | Ollama, ChromaDB, Haystack | 7 |

Open the AWS account only in stage 6, because free credits expire. Set a budget alert on the first day.

## Models

The budget is $0 a month. Never turn on billing.

| Stage | Model | ID | Calls per minute | Tokens per minute | Calls per day |
|---|---|---|---|---|---|
| 1 | Gemini 3.8 Flash | `gemini-3.8-flash` | 5 | 250,000 | 20 |
| 2 and later | Gemini 3.5 Flash-Lite | `gemini-3.5-flash-lite` | 15 | 250,000 | 500 |
| Judge, from stage 3 | Gemma 4 31B | `gemma-4-31b-it` | 30 | 16,000 | 14,400 |
| Backup | A small Gemma 4 on Ollama | Choose when needed | No limit | No limit | No limit |

- These free limits were copied from AI Studio on 2026-12-29. They can change, so check them again before a long run.
- Flash-Lite runs the agent because the agent sends its full history with every call. Gemma's 16,000 tokens a minute may be too small for that.
- Gemma is the judge because the judge's prompts are short, and it has its own daily limit.
- Google's docs give two thinking levels for Gemma 4: `high` and `minimal`. The default in `generate()` is `medium`, so check this when adding the judge.
- Gemma 4 31B is about 20 GB. The developer's PC has 6 GB of GPU memory and 16 GB of RAM, so the backup must be a smaller model.
- The backup is a different model. Use it to keep developing, and never mix its results into another model's score.

### When the daily limit is reached

1. If it is only the per-minute limit, wait and try again.
2. If it is the daily limit, stop the run. Do not switch models.
3. Save each result as soon as its case is finished.
4. The next day, continue with the cases that are left. A half-finished case starts again.
5. Continue only with the same model, prompt and code. If any of them changed, start a new run.

## GitHub calls

| Step | Call |
|---|---|
| PR details | `GET /repos/{owner}/{repo}/pulls/{number}` |
| Changed files | `GET /repos/{owner}/{repo}/pulls/{number}/files` |
| Code at that commit | `GET /repos/{owner}/{repo}/tarball/{sha}` |
| Post the review | `POST /repos/{owner}/{repo}/pulls/{number}/reviews`, event `COMMENT` |

- Read every page of changed files.
- Set timeouts, and retry with longer waits.
- Start with a read-only token. Add write access in stage 4.
- Line comments work only on lines in the diff. If the broken code is elsewhere, comment on the changed line and name the other place.

## When something goes wrong

| Problem | Action |
|---|---|
| A finding has a wrong line or quote | Send the errors back once, then drop it |
| 10 steps used | Ask the agent to submit what it has |
| API failure | Retry with waits, then mark the job as failed |
| Daily model limit reached | Save progress, stop, and continue the next day |
| New commit during a review | Cancel, and review the newest commit |
| The same job arrives twice | Do not post twice |
| PR is too big | Review the riskiest files, and say which were skipped |

## Static analysis (stage 5)

Python runs it before the agent, on the old and new code, and keeps only new warnings. Warnings are hints for the agent to check. Use our own config, because a PR's config can load code.

## Memory

| Type | Holds | Stored in | Lasts |
|---|---|---|---|
| Short-term | Messages, tool results, findings | State object | One review |
| Long-term | Past reviews, findings, feedback | PostgreSQL | Until deleted |
| Lessons (stage 7) | Useful comments from closed PRs | ChromaDB | Until re-indexed |

## Knowledge (stage 7)

`search_knowledge` searches repo docs and lessons from closed PRs. `search_code` stays the tool for exact questions, such as "who calls this function?".

- Index only the main branch, never a PR.
- Learn only from maintainers' comments.
- Keep the source of every lesson.
- During an eval, use only PRs closed before the test PR was opened.
