# StockBook

An AI stock-keeper for Nigerian shops, run from a chat.

Small shops lose stock without knowing it. Half of informal sales are paid in cash, and bank or POS statements only show money, never items. StockBook keeps track of the stock that comes in and the stock left on the shelf, works out what should have sold, and checks that against the money. Whatever doesn't match is reported as a naira figure: **the gap**.

- **Live dashboard:** https://dashboard-production-d3503d4b.up.railway.app
- **Bot:** [@infostockbookbot](https://t.me/infostockbookbot) on Telegram

## How it works

| Step | Who | In the chat |
|---|---|---|
| Sign up | Owner | Shop name, owner and staff numbers on the dashboard, then share the phone number with the bot once |
| Shelf count | Staff | A photo of the shelf at closing. StockBook counts it and asks for corrections |
| Restock | Staff or owner | A voice note or receipt photo, in English or Pidgin. Counts only after a reply of `1` to confirm |
| Cash | Staff | `cash 46250` every evening |
| Statements | Owner | Forward a Moniepoint, OPay, Palmpay or bank statement. Totals are checked; re-uploads are never counted twice |
| The check | StockBook | After each count it compares expected sales with card, transfer and cash money in |
| Alerts | Owner | A short message such as "about ₦19,200 of stock left the shelves with no matching payment or cash" |
| Questions | Owner | "Wetin dey finish?", `report`, `team`, `add Musa 0803 123 4567` |
| Weekly report | Owner | Every Sunday at 19:00 |

Sign-in to the dashboard has no password: the owner enters their phone number and gets a one-time code in the chat.

## Rules the code keeps

- **Numbers come from code, never from the AI.** Every figure is computed in Python from Postgres. The language model only reads inputs (photos, voice notes, statements) into checked JSON and writes the wording around numbers it is given.
- **Never accuse anyone.** Alerts name a time window and a product category, never a person.
- **Confirm before counting.** Restocks parsed by AI count only once someone confirms them.
- **Cash counts.** A missing cash day widens the uncertainty band instead of being treated as zero.
- **A negative gap means data needs checking,** not a surplus.

## The check

For the period between two shelf counts:

```
units_sold     = opening + confirmed_restocks - closing        (per item)
expected_sales = sum(units_sold x selling_price)
recorded_money = sale credits from statements + cash counts
gap            = expected_sales - recorded_money
```

`backend/app/reconcile.py` is pure (no database or AI calls) and uses `Decimal` for money.

## Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2 (async), Alembic, APScheduler, Pydantic v2
- **AI:** Groq (OpenAI-compatible) for extraction, chat and vision; Whisper on Groq for voice notes
- **Parsing:** pdfplumber, pandas, openpyxl, rapidfuzz for item names
- **Database and media:** Neon Postgres and Neon object storage (S3 API)
- **Chat:** Telegram Bot API (a WhatsApp Cloud API adapter is built and can be switched on with `CHANNEL=whatsapp`)
- **Dashboard:** Next.js 15, TypeScript, Tailwind, Recharts; reads Neon, and writes only through the backend API
- **Hosting:** Railway (backend and dashboard)

## Repository

```
backend/
  app/
    main.py            FastAPI app, Telegram polling, scheduler start
    inbound.py         message pipeline; router.py picks the handler
    channels/          telegram.py, whatsapp.py behind one interface
    handlers/          shelf, restocks, cash, statements, chat, team
    parsing/           statement rules, AI fallback, totals check, classification
    llm/               Groq client, prompts, tools
    reconcile.py       the check (pure)
    reports.py         alerts and weekly report text
    scheduler.py       20:00 cash reminder, 21:30 alerts, Sunday report
    api.py, auth.py    sign-up, sign-in codes, team changes for the dashboard
    seed.py            demo shop (100 items) and a demo week
  alembic/             migrations
  tests/               pytest
dashboard/             Next.js app: landing, sign-up, sign-in, overview, team
docs/deploy.md         deployment steps
```

## Run it locally

Backend (from `backend/`, with `.env` copied from the repo-root `.env.example`):

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
alembic upgrade head
python -m app.seed                   # demo shop
python -m app.seed --demo-week --yes # optional: a week of demo data with a planted gap
uvicorn app.main:app --reload --port 8000
```

Only one copy of the bot may poll Telegram at a time, so stop the local server before the deployed one runs (and the other way round).

Dashboard (from `dashboard/`, with `.env.local` copied from `dashboard/.env.example`):

```bash
npm install
npm run dev
```

## Tests

```bash
cd backend
pytest -q
ruff check . && ruff format --check .
```

Database tests need a Postgres URL in `TEST_DATABASE_URL`; without it they are skipped.

## Deploy

See [docs/deploy.md](docs/deploy.md).
