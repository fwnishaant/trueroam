# 001: Models and quotas

**Date:** 2026-12-16. **Status:** accepted for Phase 2, to be checked again in Phase 4.

## Decision

| Job | Model | Backup |
|---|---|---|
| Plan and write | `gemini-3.5-flash-lite` | `gemini-3.8-flash` (slow) |
| Check claims | Groq `openai/gpt-oss-120b` | Groq `qwen/qwen3.8-27b` |

The checker comes from a different company than the writer, so they are less likely to share the same mistakes.

## Scores

`tra compare-models` ran ten fixed cases: 3 choosing a source, 3 answering from a passage and 4 checking claims.

| Model | Score | Average time | Tokens | Result |
|---|---|---|---|---|
| `qwen/qwen3.8-27b` | 10/10 | 0.2 s | 1,548 | Finished |
| `openai/gpt-oss-20b` | 10/10 | 0.5 s | 3,085 | Finished |
| `openai/gpt-oss-120b` | 10/10 | 0.7 s | 3,113 | Finished |
| `gemini-3.5-flash-lite` | 10/10 | 3.4 s | 830 | Finished. An earlier run stopped at 5/5 with error 503 |
| `gemini-3.8-flash` | 10/10 | 29.3 s | 1,934 | Finished. Two earlier runs stopped with error 503 |
| `gemma-4-31b-it` | Not finished | 23 to 47 s | - | Five runs, all stopped with error 503. One unusable reply |
| `gemini-4-neon` | Not tested | - | - | Free limit reached before any answer |

**What this does not show:** five models tie at 10/10, so these easy cases cannot say which is most accurate. `gpt-oss-120b` was chosen as checker because it is the largest of the Groq models tested, not because it scored higher. Phase 4 must compare the checkers on real claims. **Phase 4 did (2026-12-20):** on 40 known claims, `gpt-oss-120b` kept 1 or 2 of 16 wrong claims (two runs), `qwen3.8-27b` 3 and `gpt-oss-20b` 7, so the choice stands ([report](../reports/phase-4-checkers.md)).

## Limits

| Service | Free limit | Where it comes from |
|---|---|---|
| Groq, each of the three models | 100 requests a day, 8,000 tokens a minute | Reply headers for our own key |
| Groq, each of the three models | 10 requests a minute, 200,000 tokens a day | [Groq's limits page](https://console.groq.com/docs/rate-limits). Not confirmed for the free plan |
| `gemini-3.5-flash-lite` | 500 requests a day, 15 a minute, 250,000 tokens a minute | The owner's AI Studio page, 2026-12-16 |
| `gemini-3.8-flash` | 20 requests a day, 5 a minute, 250,000 tokens a minute | The owner's AI Studio page, 2026-12-16 |
| Gemini, all models | The daily count resets at midnight Pacific time. All keys in one Google project share it | [Gemini's limits page](https://aistudio.google.com/docs/rate-limits) |
| Tavily | 1,000 credits a month, no card. A basic search costs 1, an advanced search 2 | [Tavily's credits page](https://docs.tavily.com/documentation/api-credits) |

## What this means for the design

- The checker's 100 requests a day is the tightest limit on normal use. Check several claims in one request.
- The Gemini backup allows only 20 requests a day, so it covers short failures, not a full day.
- The owner's other app uses the same Google project, so both apps share these limits.
- Gemini often answers with error 503. The agent needs a retry with a wait, then the backup model.
- Tavily allows about 33 basic searches a day, so use stored guides first.
