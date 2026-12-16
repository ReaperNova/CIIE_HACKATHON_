# SecondServe AI pipeline

The service behind `AI_PIPELINE_URL`. It looks at each new donation's photo and words, and answers with the contract in section 10 of [the spec](../docs/MASTER_PROMPT.md).

**It does not check food safety.** An approval means that nothing looked wrong. The donor stays responsible for the food.

## How it decides

1. **Words.** Simple rules look for warnings in the donor's text, such as "smells bad", "expired" or "बासी".
2. **Photo.** A Claude vision model reports what the photo shows, including any text in it. It reports observations only. The code in `pipeline/decision.py` makes the decision.

| Answer | When |
|---|---|
| `APPROVED` | The photo shows food that fits the name, and nothing raised a doubt |
| `REJECTED` | A clear problem: not food, visibly spoiled, or stated to be unfit to eat |
| `NEEDS_REVIEW` | Any doubt, a warning phrase, food more than 24 hours old at the deadline, or a check that could not be completed |

A warning phrase can be a false alarm ("not spoiled"), so on its own it only sends the listing to an admin. Without `ANTHROPIC_API_KEY`, every listing goes to an admin.

The donor's text and photo are sent to the Claude API. The pickup location is not, and it is not stored.

## Run locally

```bash
cd ai_pipeline
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env   # then set AI_PIPELINE_API_KEY
.venv/bin/uvicorn pipeline.main:app --port 8001
```

Then set these in `backend/.env` and restart the backend:

```
AI_MOCK_MODE=false
AI_PIPELINE_URL=http://localhost:8001
AI_PIPELINE_API_KEY=<the same key>
```

To check photos, also set `ANTHROPIC_API_KEY` (from https://platform.claude.com) and `IMAGE_HOSTS` (the host name in `SUPABASE_URL`) in `ai_pipeline/.env`. `VISION_MODEL` switches to another Claude model. The photo check uses paid API credits.

## Checks

```bash
.venv/bin/pytest && .venv/bin/ruff check . && .venv/bin/ruff format --check .
```

The tests use stand-ins for the photo host and the Claude API, so they need no key and cost nothing.

## Deploy on Render

1. Create a Blueprint from this repository and choose `ai_pipeline/render.yaml` as its path.
2. Fill in the values it asks for:
   - `DATABASE_URL`: the Supabase database works. Use its **session pooler** address. The service keeps its table in a separate `ai_pipeline` schema.
   - `ANTHROPIC_API_KEY`
   - `IMAGE_HOSTS`
3. On the backend, set `AI_MOCK_MODE=false`, `AI_PIPELINE_URL` to the new address, and `AI_PIPELINE_API_KEY` to the value that Render generated.

Do not use SQLite on Render's free plan: its disk is wiped whenever the service sleeps, and the backend would then ask for submissions that no longer exist. A sleeping service takes about a minute to wake. During that time the backend uses its own fallback and then tries again.
