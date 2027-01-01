# Decision: start with one prompt, and use Flash-Lite for the agent

Date: 2027-01-01

## Problem

Before building an agent, we needed to know that the basic path works: fetch a real PR, send it to a model, and print a review. We also needed a model that fits a budget of $0.

## Choice

- **One prompt that sees only the title, description and diff.** It is the simplest reviewer that could work. It is also the baseline: in stage 3, the agent must beat it.
- **Gemini 3.8 Flash for stage 1.** Its free limit of 20 calls a day is enough for a few test runs.
- **Gemini 3.5 Flash-Lite for the agent, from stage 2.** It allows 500 calls a day and 250,000 tokens a minute. One comparison needs up to 1,200 calls, which is about 3 days.

## Rejected

- **Gemini 3.8 Flash for the agent.** At up to 10 calls a review, 20 calls a day is about 2 reviews.
- **Gemma 4 31B for the agent.** It allows 14,400 calls a day, but only 16,000 tokens a minute. The agent sends its full history with every call, so one large call may not fit. We have not measured this yet. Gemma will be the judge instead, because those prompts are short.
- **Paid models.** They do not fit the budget.

## Result

| Test | Result |
|---|---|
| `first_eval.py`, change with a bug | Found in 5 of 5 runs |
| `first_eval.py`, clean change | False alarm in 0 of 5 runs |
| `review.py` on psf/black#6007 | "NO BUGS" |
| `pytest` | 41 passed |

This shows that the path works. It does not show that the reviews are good:

- The eval case was easy. The prompt said that `db.find()` can return `None`, and it included the calling code.
- We do not know the right answer for the real PR, so "NO BUGS" cannot be scored.
- No test needed code from outside the prompt. That is what the agent's tools are for.

## What we learned

All the tests with fake GitHub replies passed, but the first real request failed. Antivirus software had replaced GitHub's certificate with its own, and `httpx` did not trust it. The fix was to use the system's trusted certificates, with checking still on.

Fake tests check our logic. They cannot check the real connection, so each part that talks to an outside service also needs one real run.
