# CLAUDE.md

Guidance for Claude Code when working in this repository.

## What this project is

StockBook is an AI stock-keeper for Nigerian shops, used through WhatsApp. Shop owners upload the POS and bank statements they already receive (Moniepoint, OPay, Palmpay, banks), log restocks by voice note or receipt photo, and staff send shelf photos and a daily cash count. StockBook reconciles stock movement against the money trail and reports the naira gap ("leakage") as a plain-language WhatsApp alert. Owners can also ask questions in English or Pidgin ("Wetin dey finish?").

This is a solo hackathon build. The goal is a working end-to-end demo, not a production system. `TODO.md` holds the phased plan, data model, architecture and demo script. Read it before starting any task and tick boxes as you finish them.

## Core principles (do not break these)

1. **Numbers come from code, never from the LLM.** Every figure that reaches a user (leakage, totals, counts, stock levels) is computed in Python from Postgres. The LLM only extracts structured data from inputs and writes wording around numbers it is given.
2. **Validate LLM output.** All LLM extraction uses strict JSON schemas validated with Pydantic. Alert text must contain the exact leakage figure string from the engine. If validation fails, fall back to a fixed template.
3. **Store provenance.** Every AI-extracted row stores `confidence` (0 to 1) and `source_ref` (storage path or message id).
4. **Never accuse people.** Alerts and reports describe gaps by time window and product category only. Never name a staff member or imply who took anything.
5. **Confirm before counting.** Restocks parsed from voice or photos only count in reconciliation once confirmed (`confirmed = true`).
6. **Cash matters.** About half of informal sales are cash. Reconciliation must include `cash_counts`. A missing cash day widens the confidence band, it is not treated as zero without saying so.
7. **Channel-agnostic logic.** Handlers work on `IncomingMessage` and call `channel.send_text`. Nothing outside `app/channels/` knows about WhatsApp or Telegram specifics.
8. **Keep scope tight.** If a feature is not in the current phase of `TODO.md`, don't build it. Suggest it instead.

## Tech stack

- Backend: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 async, Alembic, APScheduler
- Database: Neon Postgres (free plan, created through the Vercel Marketplace). Pooled URL for the app, direct URL for Alembic
- File storage: Neon Object Storage bucket `stockbook-media` (S3 API via boto3; any S3-compatible store works by changing `S3_*`). In dev without `S3_*` keys, media falls back to `backend/.media/`
- LLM: **Groq** (OpenAI-compatible API, decided 2026-12-12 for cost; was Anthropic). `MODEL_SMART` (`openai/gpt-oss-120b`) for statement fallback and summaries. `MODEL_FAST` (`openai/gpt-oss-20b`) for chat, classification and voice-note parsing. `MODEL_VISION` (`qwen/qwen3.8-27b`) for shelf photos and receipts
- Speech to text: Whisper on Groq (`WHISPER_MODEL`, default `whisper-large-v3-turbo`)
- Parsing: pdfplumber, pandas, openpyxl, rapidfuzz for item matching
- Channels: **Telegram Bot API runs the demo** (decided 2026-12-12: Meta business profile checks blocked WhatsApp). WhatsApp Cloud API adapter is built and tested but parked; switch with `CHANNEL=whatsapp`
- Dashboard: Next.js 15 App Router, TypeScript, Tailwind, shadcn/ui, Recharts, read-only from Neon; owner sign-up and code sign-in go through the backend `/api` (plus a view-only demo login)
- Tests: pytest, pytest-asyncio, httpx

## Repository layout

```
backend/app/
  (also: inbound.py message pipeline, identity.py phone/sender lookup, storage.py S3 uploads)
  main.py          FastAPI app, routers, scheduler startup
  config.py        settings from env (pydantic-settings)
  db.py, models.py, schemas.py
  channels/        base.py (interfaces), whatsapp.py, telegram.py
  router.py        message kind -> handler
  handlers/        statements.py, restocks.py, shelf.py, cash.py, chat.py
  parsing/         statement_rules.py, statement_llm.py, totals_check.py
  llm/             client.py, prompts.py, tools.py
  speech.py, ledger.py, reconcile.py, price_match.py, reports.py, scheduler.py, seed.py
backend/tests/     unit tests + fixtures/ (sample statements, photos, voice notes)
dashboard/         Next.js app
demo/              script.md and assets for the live demo
```

## Commands

```bash
# Backend setup
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Database
alembic upgrade head
python -m app.seed                    # demo shop + demo week

# Run
uvicorn app.main:app --reload --port 8000
ngrok http 8000                       # expose webhook locally

# Tests and lint
pytest -q
ruff check . && ruff format .

# Dashboard
cd dashboard
npm install
npm run dev
```

On Windows (PowerShell), from `backend/`:

```powershell
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -e ".[dev]"
.venv\Scripts\Activate.ps1
pytest -q; ruff check .; ruff format .
uvicorn app.main:app --reload --port 8000
```

`.env` lives in `backend/` (copy from the repo-root `.env.example`). Camelot is not used; pdfplumber only.

## Environment

Copy `.env.example` to `.env`. Required keys: `DATABASE_URL`, `DATABASE_URL_DIRECT`, `S3_ENDPOINT`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` (plus `S3_REGION`, `S3_BUCKET`), `GROQ_API_KEY`, `CHANNEL`, plus the active channel's keys: `TELEGRAM_BOT_TOKEN` (telegram) or `WA_PHONE_NUMBER_ID`, `WA_ACCESS_TOKEN`, `WA_VERIFY_TOKEN`, `WA_APP_SECRET` (whatsapp). Never commit `.env` or real statements. Never log full statement contents or access tokens.

## Domain rules

### Reconciliation (`reconcile.py`)

For a period between two shelf counts:

```
units_sold_i     = opening_i + confirmed_restocks_i - closing_i
expected_sales   = sum(units_sold_i * selling_price_i)
recorded_money   = sum(sale credits in period) + sum(cash_counts in period)
leakage          = expected_sales - recorded_money
band             = sum(expected_value_i * (1 - confidence_i))
```

- Keep `reconcile.py` pure: no DB calls, no LLM calls. Inputs are plain dataclasses, output is a dataclass.
- Negative leakage means missing data (unlogged restock, bad count). Report it as "data needs checking", never as a surplus.
- All quantities are stored in base units. Convert cartons and crates with `items.units_per_pack`.
- Use `Decimal` for money. Never use float for naira amounts.

### Statements

- Try `statement_rules.py` (known layouts) first, then `statement_llm.py` as fallback.
- Always run `totals_check.py`. If parsed totals differ from the statement by more than 0.5%, don't save, and ask the owner for a clearer file.
- Classify credits and debits: `sale | personal | supplier | loan | refund | expense | withdrawal | unknown`. Apply rule shortcuts (POS card payment = sale) before the LLM.
- Deduplicate on `(shop_id, channel, ts, amount, narration)` so re-uploads are safe.

### Messages and tone

- Replies are short, friendly and plain. Use naira with the ₦ sign and thousands separators (₦84,000).
- Understand Pidgin and English input. Reply in the language the user wrote in when possible.
- For slow jobs (statements, photos), send "Working on it..." immediately, then the result.
- Outside the 24-hour WhatsApp window, use an approved utility template for alerts.

## Coding conventions

- Type hints everywhere. Pydantic models for all external data and LLM outputs.
- Small, testable functions. Business logic lives outside FastAPI route functions.
- Async for I/O (DB, HTTP, LLM). Pure sync for maths.
- Each LLM call goes through `llm/client.py`, which handles model choice, retries with backoff, timeouts and JSON validation.
- Prompts live in `llm/prompts.py` as named constants, not inline strings.
- Write or update tests with every change to parsing, reconciliation or the router.
- Keep commits small, with messages describing the change.

## Working agreement for Claude Code

- Before starting, read `TODO.md`, find the current phase and confirm which tasks you're doing.
- Tick boxes in `TODO.md` when a task is done and tested.
- If a task needs something you don't have (sample statements, API keys, Meta setup), stop and ask instead of inventing data.
- Don't add dependencies outside the stack above without saying why.
- Don't change the data model without updating `TODO.md` section 4 and adding an Alembic migration.
- When a phase is done, summarise what works, how to test it, and what's left.
