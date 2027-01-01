# PR Reviewer

An AI agent that reviews Python pull requests on GitHub. It posts a few useful comments, each with evidence, and stays quiet when it finds nothing important.

The model proposes problems. Code checks them before anything is posted.

## Status

Stage 1 of 7: a first review in the terminal.

## Set up

```
pip install "google-genai>=2.3.0" "httpx>=0.28" pytest
```

Set your key in the terminal. Never commit it.

```
# Mac or Linux
export GEMINI_API_KEY="your-key"

# Windows PowerShell
$env:GEMINI_API_KEY="your-key"
```

`.env.example` lists every key the project uses. The code does not read `.env`, so set the keys in the terminal.

The project uses free models only. Keep billing off, and send only public code: Google may use free-tier content to improve its products.

## Run the first eval

```
python first_eval.py
```

It reviews one small change with a bug and one without, 5 times each.

## Review a PR

```
python review.py https://github.com/OWNER/REPO/pull/NUMBER
```

It prints the review in the terminal and posts nothing. Each run is one model call.

## Check tool calling

```
python first_tool_call.py
```

It makes two model calls, and shows whether the model can call a tool and use the result.

The model is Gemini 3.5 Flash-Lite. Set `MODEL` in the terminal to use another one.

## Run the tests

```
pytest
```

They use fake GitHub and model replies, so they need no internet and no keys.

## Project files

| File | What it holds |
|---|---|
| `AGENTS.md` | Rules for AI coding agents |
| `docs/spec.md` | What we are building, and when it is done |
| `docs/architecture.md` | How the parts fit together |
| `docs/agent.md` | The review agent: prompt, tools, loop, findings |
| `docs/evaluation.md` | How we measure quality |
| `docs/tasks.md` | What to do next |
| `docs/questions.md` | Ideas and questions for later |
| `docs/decisions/` | One short note per stage: what was chosen and why |
| `.claude/skills/` | Steps for repeated tasks |
