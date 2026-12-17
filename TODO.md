# StockBook: Build Plan (Solo Hackathon)

StockBook is an AI stock-keeper on WhatsApp for Nigerian shops. Owners upload the POS and bank statements they already get, log restocks by voice note or receipt photo, and staff send shelf photos and a daily cash count. StockBook reconciles stock movement against the money trail and reports the naira gap ("leakage").

Target: a working end-to-end demo in 7 to 10 focused days.

The demo must show one flow working all the way through:
statement upload + restock voice note + shelf photo + cash count -> leakage alert with a naira figure -> "Ask StockBook" answers.

---

## 0. Ground rules for this build

- Numbers come from Python and Postgres. The LLM never does arithmetic that ends up in a report.
- Every AI-extracted row stores `confidence` and `source_ref` (the file or message it came from).
- Alerts describe gaps by time window and product category. They never name or accuse a person.
- **The demo runs on Telegram** (decided 2026-12-12: Meta's business profile checks blocked the WhatsApp number). WhatsApp stays the product's main channel in the pitch; its adapter is built, tested and parked behind `CHANNEL=whatsapp`. The web dashboard is read-only for the demo.
- Bot logic is channel-agnostic, so switching back to WhatsApp is a config change.
- Keep scope tight. If it isn't in the demo script, it goes in "Post-hackathon".

---

## 1. Tech stack

| Layer | Choice |
| --- | --- |
| Chat channel | Telegram Bot API for the demo (polling). WhatsApp Cloud API built and parked |
| Backend | Python 3.12, FastAPI, Uvicorn, Pydantic v2 |
| Database | Neon Postgres, free plan, created via the Vercel Marketplace (was Supabase) |
| File storage | Neon Object Storage bucket `stockbook-media`, S3 API via boto3 (was Supabase Storage, then Cloudflare R2; switched 2026-12-12, free 5 GB during beta) |
| Dashboard auth | Owner sign-up and passwordless sign-in with a 6-digit code sent by the bot (added 2026-12-15); view-only demo login kept for judges (was Supabase Auth) |
| DB access | SQLAlchemy 2.0 (async) + Alembic migrations |
| LLM | Groq, OpenAI-compatible API (was Anthropic; switched 2026-12-12 for cost). `openai/gpt-oss-120b` smart, `openai/gpt-oss-20b` fast, `qwen/qwen3.8-27b` vision |
| Speech to text | Whisper on Groq (`whisper-large-v3-turbo`) |
| PDF / table parsing | pdfplumber, pandas, openpyxl (Camelot dropped) |
| Price matcher | Bounded subset-sum in pure Python (OR-Tools only if needed) |
| Jobs | APScheduler inside the API process for the demo |
| Dashboard | Next.js 15 (App Router), TypeScript, Tailwind, shadcn/ui, Recharts |
| Deploy | Backend on Render or Railway. Dashboard on Vercel. DB and media on Neon |
| Tunnel for local webhooks | ngrok or cloudflared |
| Testing | pytest, pytest-asyncio, httpx test client |
| Lint / format | ruff check + ruff format (Python). eslint, prettier (TS) |

---

## 2. Architecture

```
            +-------------------+        +------------------+
 Owner /    |  WhatsApp Cloud   |        |   Telegram Bot   |
 Staff  --->|  API (webhook)    |        |   (fallback)     |
            +---------+---------+        +--------+---------+
                      |                           |
                      v                           v
              +-----------------------------------------+
              |  FastAPI  /webhooks/whatsapp, /telegram  |
              |  channel adapters -> IncomingMessage     |
              +--------------------+--------------------+
                                   |
                                   v
              +-----------------------------------------+
              |  Router: classify message type           |
              |  (document, image, audio, text, number)  |
              +----+---------+---------+---------+------+
                   |         |         |         |
                   v         v         v         v
            Statement   Restock    Shelf      Agent (Ask
            parser      logger     counter    StockBook)
            (pdf/csv/   (whisper   (vision)   tool-use loop
             xlsx/img)   + LLM)                    |
                   |         |         |           |
                   v         v         v           v
              +-----------------------------------------+
              |  Ledger service (Postgres, event-based)  |
              |  money_events  stock_events  cash_counts |
              +--------------------+--------------------+
                                   |
                                   v
              +-----------------------------------------+
              |  Reconciliation engine (pure Python)     |
              |  -> reconciliations table                |
              +--------------------+--------------------+
                                   |
                    +--------------+--------------+
                    v                             v
          WhatsApp alert / report         Next.js dashboard
          (LLM writes the wording,        (ledger timeline,
           numbers from engine)            leakage breakdown)
```

### Reconciliation logic (the core)

For each period P between two shelf counts (count at t0, count at t1):

```
for each item i:
    opening_i   = count at t0
    restocked_i = sum(restock quantities in (t0, t1])
    closing_i   = count at t1
    units_sold_i = opening_i + restocked_i - closing_i
    expected_value_i = units_sold_i * selling_price_i

expected_sales = sum(expected_value_i)
recorded_money = sum(money_events where class = 'sale' and ts in P)
               + sum(cash_counts where date in P)
leakage = expected_sales - recorded_money
```

- Confidence band: widen the range using item-level count confidence, e.g. `band = sum(expected_value_i * (1 - confidence_i))`.
- Breakdowns: leakage by day (spread expected sales by day using statement sales shape), and by item category.
- Negative leakage (more money than goods) usually means a missed restock or wrong count. Flag it as a data problem, not good news.

---

## 3. Repo layout

```
stockbook/
  CLAUDE.md
  TODO.md
  .env.example
  backend/
    pyproject.toml
    app/
      main.py                 # FastAPI app, routers, scheduler start
      config.py               # pydantic-settings
      db.py                   # engine, session
      models.py               # SQLAlchemy models
      schemas.py              # Pydantic schemas (incl. LLM JSON schemas)
      channels/
        base.py               # IncomingMessage, OutgoingMessage, Channel protocol
        whatsapp.py           # webhook verify, parse, media download, send
        telegram.py
      router.py               # message type -> handler
      handlers/
        statements.py
        restocks.py
        shelf.py
        cash.py
        chat.py
      parsing/
        statement_rules.py    # per-provider layout parsers
        statement_llm.py      # LLM fallback with strict schema
        totals_check.py
      llm/
        client.py             # Groq (OpenAI-compatible) wrapper, retries, model choice
        prompts.py
        tools.py              # agent tool definitions -> ledger functions
      speech.py               # whisper wrapper
      ledger.py               # write/read events
      reconcile.py            # pure functions, fully unit tested
      price_match.py
      reports.py              # builds alert payloads from reconcile output
      scheduler.py
      seed.py                 # demo shop + demo week
    tests/
      fixtures/               # sample statements, photos, voice notes
      test_reconcile.py
      test_statement_parsing.py
      test_price_match.py
      test_router.py
    alembic/
  dashboard/
    (Next.js app)
  demo/
    script.md
    assets/                   # statement PDFs, shelf photos, voice notes for the live demo
```

---

## 4. Data model

Lines marked `-- added` were added on 2026-12-11 during Phase 1 review (migration `0001_initial` includes them).

```sql
create table shops (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  owner_phone text not null unique,
  channels text[] default '{}',           -- e.g. {moniepoint, opay, gtbank}
  created_at timestamptz default now()
);

create table staff (
  id uuid primary key default gen_random_uuid(),
  shop_id uuid references shops(id) on delete cascade,
  phone text not null,
  name text,
  role text default 'staff',              -- owner | staff
  telegram_user_id bigint unique,         -- added: Telegram gives no phone, linked via shared contact
  unique (shop_id, phone)                 -- added
);

create table items (
  id uuid primary key default gen_random_uuid(),
  shop_id uuid references shops(id) on delete cascade,
  name text not null,
  category text,
  unit text default 'unit',               -- unit | carton | crate | bag
  units_per_pack int default 1,
  selling_price numeric(12,2),
  cost_price numeric(12,2),
  aliases text[] default '{}'
);

create table stock_events (
  id uuid primary key default gen_random_uuid(),
  shop_id uuid references shops(id) on delete cascade,
  item_id uuid references items(id),
  type text not null,                     -- opening | restock | count | adjustment
  quantity numeric(12,2) not null,        -- always in base units
  source text not null,                   -- voice | photo | receipt | manual
  confidence real default 1.0,
  source_ref text,                        -- storage path or message id
  confirmed boolean default false,
  unit_cost numeric(12,2),                -- added: cost per base unit if the restock gives one
  ts timestamptz not null default now()
);

create table money_events (
  id uuid primary key default gen_random_uuid(),
  shop_id uuid references shops(id) on delete cascade,
  amount numeric(14,2) not null,
  direction text not null,                -- credit | debit
  channel text,                           -- moniepoint | opay | palmpay | bank
  counterparty text,
  narration text,
  class text,                             -- sale | personal | supplier | loan | refund | expense | withdrawal | unknown
  confidence real default 1.0,
  source_ref text,
  confirmed boolean default false,        -- added: owner checked an uncertain classification
  ts timestamptz not null,
  unique nulls not distinct (shop_id, channel, ts, amount, narration)   -- dedupe repeated uploads (added: nulls not distinct)
);

create table cash_counts (
  id uuid primary key default gen_random_uuid(),
  shop_id uuid references shops(id) on delete cascade,
  date date not null,
  amount numeric(14,2) not null,
  reported_by uuid references staff(id),
  source_ref text,                        -- added: message id of the cash message
  unique (shop_id, date)
);

create table reconciliations (
  id uuid primary key default gen_random_uuid(),
  shop_id uuid references shops(id) on delete cascade,
  period_start timestamptz not null,
  period_end timestamptz not null,
  expected_sales numeric(14,2),
  recorded_money numeric(14,2),
  leakage numeric(14,2),
  band numeric(14,2),
  by_category jsonb,
  by_day jsonb,
  by_item jsonb,                          -- added: per-item rows from reconcile output
  status text,                            -- added 2026-12-13 (0003): gap | within_band | check_data
  alerted_at timestamptz,                 -- added 2026-12-13 (0003): when the owner was alerted
  created_at timestamptz default now()
);

create table messages (                   -- audit log of every inbound/outbound message
  id uuid primary key default gen_random_uuid(),
  shop_id uuid references shops(id),
  direction text,                         -- in | out
  channel text,                           -- whatsapp | telegram
  sender text,
  kind text,                              -- text | audio | image | document
  body text,
  media_ref text,
  external_id text unique,                -- added: provider message id, makes webhook retries idempotent
  created_at timestamptz default now()
);

create table pending_replies (            -- added 2026-12-12 (migration 0002): the one open question per person
  id uuid primary key default gen_random_uuid(),
  shop_id uuid references shops(id) on delete cascade,
  staff_id uuid not null unique references staff(id) on delete cascade,
  kind text not null,                     -- restock_confirm | new_item | shelf_review | money_check
  payload jsonb not null default '{}',    -- event ids, items waiting for a price
  created_at timestamptz default now()
);

create table login_codes (                -- added 2026-12-15 (migration 0004): owner dashboard sign-in codes, sent by the bot
  id uuid primary key default gen_random_uuid(),
  staff_id uuid not null references staff(id) on delete cascade,
  code_hash text not null,                -- HMAC of the 6-digit code, never the code itself
  created_at timestamptz not null default now(),
  expires_at timestamptz not null,        -- 10 minutes after created_at
  attempts int not null default 0,        -- wrong guesses; the code dies at 5
  used_at timestamptz
);
```

---

## 5. Environment variables (`.env.example`)

```
# Core
APP_ENV=dev
DATABASE_URL=postgresql+asyncpg://...
DATABASE_URL_DIRECT=        # Neon direct (non-pooler) URL, used by Alembic
TIMEZONE=Africa/Lagos

# File storage (S3-compatible; Neon Object Storage for the demo)
S3_ENDPOINT=
S3_REGION=us-east-1
S3_ACCESS_KEY_ID=
S3_SECRET_ACCESS_KEY=
S3_BUCKET=stockbook-media

# AI models: Groq
GROQ_API_KEY=
MODEL_SMART=openai/gpt-oss-120b
MODEL_FAST=openai/gpt-oss-20b
MODEL_VISION=qwen/qwen3.8-27b
WHISPER_MODEL=whisper-large-v3-turbo

# WhatsApp Cloud API
WA_PHONE_NUMBER_ID=
WA_ACCESS_TOKEN=
WA_VERIFY_TOKEN=
WA_APP_SECRET=              # for X-Hub-Signature-256 verification
WA_GRAPH_VERSION=v23.0
WA_ALERT_TEMPLATE=          # approved utility template for alerts outside 24h

# Telegram (demo channel)
TELEGRAM_BOT_TOKEN=
CHANNEL=telegram            # telegram (demo) | whatsapp (parked)
TELEGRAM_BOT_USERNAME=      # optional; looked up from Telegram when empty

# Owner accounts (added 2026-12-15). Same two values in the dashboard.
SESSION_SECRET=             # signs dashboard sessions
DASHBOARD_API_KEY=          # only the dashboard may call /api
DASHBOARD_URL=              # public dashboard address, shown to unknown chat senders

# Demo
DEMO_SHOP_PHONE=
DEMO_STAFF_PHONE=
```

---

## 6. Phases and tasks

### Phase 0: Setup (half a day)

- [ ] Start Meta Business verification and create the WhatsApp Cloud API app on day one (approval can be slow) — **parked 2026-12-12, demo uses Telegram; app + business "Stock Keeper" exist, profile incomplete**
- [ ] Add your own number as a test recipient on the Meta test number — **parked**
- [x] Create Telegram bot with BotFather (now the demo channel): @infostockbookbot
- [x] Create Neon Postgres (Vercel → Storage → Neon, free plan) and object storage bucket `stockbook-media` (done 2026-12-12 via Vercel CLI; region us-east-1)
- [x] Get an LLM API key, set spend limits: **Groq key in (2026-12-12), replaces Anthropic + OpenAI**
- [x] Init repo with the layout above, `CLAUDE.md`, `TODO.md`, `.env.example` (`dashboard/` and `demo/` come in Phase 4)
- [x] Backend: `pyproject.toml` with fastapi, uvicorn, pydantic-settings, sqlalchemy, asyncpg, alembic, openai (client for Groq), pdfplumber, pandas, openpyxl, httpx, apscheduler, rapidfuzz, pytest, pytest-asyncio, ruff (camelot-py dropped, see next line)
- [x] Install system deps for Camelot (ghostscript) or skip Camelot and use pdfplumber only: **skipped Camelot, pdfplumber only**
- [ ] Set up ngrok/cloudflared for local webhook testing

**Done when:** `uvicorn app.main:app` runs, `/health` returns ok, env loads.

### Phase 1: Foundations (1 to 1.5 days)

- [x] `config.py` with pydantic-settings
- [x] SQLAlchemy models + first Alembic migration matching section 4
- [x] `channels/base.py`: `IncomingMessage(channel, sender, kind, text, media_bytes, media_mime, message_id)` and `send_text(to, text)`
- [x] WhatsApp webhook: GET verification with `WA_VERIFY_TOKEN`, POST handler, signature check with `WA_APP_SECRET`
- [x] WhatsApp media download (get media URL by id, then fetch bytes with token)
- [x] WhatsApp send text message (and a utility template for alerts outside the 24h window)
- [x] Telegram adapter with the same interface (polling is fine for the demo)
- [x] Message audit log into `messages`
- [x] Upload all inbound media to object storage, store `s3://bucket/key` as `source_ref`
- [x] Shop lookup by sender phone (owner or staff). Unknown number -> onboarding reply
- [x] `router.py` echo mode: reply with detected kind ("Got a PDF", "Got a voice note")
- [x] `seed.py`: one demo shop "Mama Ngozi Provisions, Minna", 100 items with owner-confirmed prices (2026-12-17) and aliases, 1 owner + 1 staff. Garri and beans are counted per paint rubber, palm oil per 75cl bottle, until the owner gives bag and gallon conversions

**Done when:** sending any message type to the bot gets a correct echo and appears in `messages`.

**Verified 2026-12-12 on Telegram:** text, voice note, photo and PDF each echoed correctly; all 16 in/out messages logged in Neon; the 3 media files stored in Neon Object Storage; owner linked via contact share.

### Phase 2: Inputs (2.5 to 3 days)

**Statements**
- [ ] Collect real sample exports: Moniepoint, OPay, one bank (GTBank or Access). Redact names. Put in `tests/fixtures/`
- [ ] `statement_rules.py`: one parser per known layout (registry in place, **empty until real exports arrive**) -> list of `MoneyEvent` dicts
- [x] `statement_llm.py`: fallback for unknown layouts and screenshots. Send PDF text or image to `MODEL_SMART` with a strict JSON schema (date, time, amount, direction, counterparty, narration, channel)
- [x] `totals_check.py`: compare parsed credits/debits to statement totals (or opening/closing balance). If mismatch > 0.5%, reply asking for a clearer file
- [x] Transaction classifier (`MODEL_FAST`): label each event sale | personal | supplier | loan | refund | expense | withdrawal | unknown with confidence
- [ ] Rule shortcuts before LLM: POS card payments -> sale; transfers to known supplier names -> supplier (POS/charges/ATM/reversal rules done; **supplier names needed from the owner**)
- [x] Dedupe on insert (unique constraint)
- [x] Reply summary: "Got your OPay statement: 214 transactions, ₦1,204,500 in, ₦640,000 out. 6 need your check." + quick-reply list of uncertain ones

**Restocks**
- [x] `speech.py`: transcribe voice note (Whisper). Pass a prompt with item names and aliases to improve accuracy
- [x] Restock parser (`MODEL_FAST`): text -> `[{item_name, quantity, unit, cost?}]`, match to `items` via aliases + fuzzy match (rapidfuzz)
- [x] Unit conversion: cartons/crates -> base units via `units_per_pack`
- [x] Receipt photo -> `MODEL_VISION` -> same structure
- [x] Confirmation message: "I logged: 20 carton Indomie (800 packs), 10 crate Coke (240 bottles). Reply 1 to confirm, 2 to fix." Only confirmed rows count in reconciliation
- [x] Unknown item -> ask "New item? What's the selling price?"

**Shelf counts**
- [x] Shelf photo -> `MODEL_VISION` with the shop's item list -> `[{item_name, count, confidence}]`
- [x] Reply with counts and let staff correct by text ("Coke 18")
- [x] First count for a shop = `opening`, later counts = `count`

**Cash**
- [x] Parse a bare number or "cash 45000" / "45k" from staff -> `cash_counts` for today
- [x] Evening reminder to staff at 8pm if no cash count yet (scheduler)

**Done when:** each input type lands correctly in the ledger from a real WhatsApp message, with tests on fixtures.

**Status 2026-12-12:** restocks, shelf counts and cash are built and tested (fake model + real Postgres); live accuracy on real voice notes and shelf photos not yet measured. Statements wait on real exports.

### Phase 3: The core (1.5 to 2 days)

- [x] `reconcile.py` as pure functions: input = events + counts + cash for a period, output = dataclass with expected_sales, recorded_money, leakage, band, by_category, by_day, per-item rows
- [x] Unit tests with hand-computed cases: zero leakage, known gap, missing restock (negative leakage), missing cash day
- [x] Trigger reconciliation after each new shelf count (period = previous count to this count)
- [x] `reports.py`: build structured alert payload from reconcile output
- [x] Alert wording by `MODEL_FAST` from the payload only. Prompt forbids changing numbers and naming people. Validate output contains the exact leakage figure string, otherwise fall back to a template
- [x] Weekly report: leakage, low-stock items (stock below threshold), top 3 sellers
- [x] Agent "Ask StockBook": tool-use loop with `MODEL_FAST` and these tools, each calling `ledger.py`:
  - [x] `stock_status()` -> current estimated stock per item
  - [x] `low_stock(threshold_days=3)` -> items likely to run out
  - [x] `top_sellers(period)` -> by units and by value
  - [x] `leakage(period)` -> latest reconciliation
  - [x] `sales_total(period)` -> money in by channel
- [x] Support Pidgin and English questions ("Wetin dey finish?", "How much I make last week?")
- [ ] Price matcher (`price_match.py`): bounded subset-sum, max 4 items per payment, used only as a hint in the dashboard. Skip if behind schedule

**Done when:** the demo week (seeded) produces one clear alert with the planted gap, and the agent answers the 3 demo questions correctly.

**Status 2026-12-13:** built and tested. The planted-gap loop (2 crates of drinks, ₦19,200) is proven in a database test; the seeded demo week itself is a Phase 4 task, so this done-when is checked again then. Price matcher skipped for now (optional).

### Phase 4: Show it (1.5 to 2 days)

**Dashboard (Next.js, read-only)**
- [x] Hard-coded demo login for the owner (user/password from env `DASHBOARD_USER`/`DASHBOARD_PASSWORD`, HMAC-signed cookie)
- [x] Page 1: headline card with this week's leakage and confidence band
- [x] Leakage by day bar chart, leakage by category bar chart (category chart shows stock value that left in gap periods, labelled as such: money can't be tied to a product)
- [x] Ledger timeline: restocks, counts, cash, statement uploads
- [x] Stock table: item, estimated stock, days left, last count
- [x] Mobile-friendly layout (judges may open it on a phone), checked at 375px

**Demo**
- [x] Build the demo week in `seed.py` so everything reconciles exactly except one planted gap: 2 crates of drinks missing on Wednesday with no matching payment (`python -m app.seed --demo-week --yes`: 1 crate Coke + 1 crate Fanta = ₦19,200 at draft prices; written to Neon 2026-12-13)
- [ ] Prepare real assets in `demo/assets/`: one statement PDF, one shelf photo before and after, one restock voice note in Pidgin
- [x] Write `demo/script.md` (see section 8); deploy configs: `backend/railway.json` (recommended), `render.yaml`, guide in `docs/deploy.md`
- [ ] Record a 3-minute backup video of the full flow
- [ ] Pitch deck: problem, research numbers, solution, live demo, why now, business model, ask

**Deploy**
- [x] Backend to Railway (2026-12-15): https://backend-production-7a9818a7.up.railway.app, Telegram polling there. Deployed with `railway up` because Railway can't see the private GitHub repo yet, so pushes don't auto-deploy
- [x] Dashboard to Railway instead of Vercel (2026-12-15): https://dashboard-production-d3503d4b.up.railway.app
- [ ] Smoke test the full flow on production from a real phone

**Done when:** the full demo runs on deployed services from your phone, twice in a row, without touching code.

### Added 2026-12-15: owner accounts (asked for by the owner of this build)

- [x] Self-service sign-up at `/signup`: shop name, owner name and phone, up to 10 staff numbers (`POST /api/signup`). A number can only belong to one person; an owner number nobody linked within 24 hours can be signed up again
- [x] Passwordless owner sign-in: 6-digit code sent to the owner's linked chat, 10 minutes, single use, hashed at rest, dies after 5 wrong tries; a new code cancels older ones (`login_codes`, migration 0004). No passwords means nothing to reset: losing access is fixed by asking for a new code
- [x] Limits: 3 codes per 15 minutes and 10 per day per phone (database), 10 code requests and 20 code checks per 15 minutes per IP, 5 sign-ups per hour per IP, 5 demo-password tries per 15 minutes per IP
- [x] Every dashboard page is scoped to the signed-in shop (session token carries the shop id, shared format with the backend)
- [x] Team page `/dashboard/team`: list (masked numbers, linked or not), add, remove (owner only; demo login is view only). Removing someone keeps their past cash counts
- [x] Owner chat commands: `team`, `add Musa 0803 123 4567`, `remove Musa`; unknown senders are pointed to sign-up when `DASHBOARD_URL` is set
- [x] Tests: `test_auth_unit.py`, `test_auth_db.py` (sign-up, codes, limits, sessions, team, chat commands, HTTP API)
- [x] Set `SESSION_SECRET` (same on both), `DASHBOARD_API_KEY` (same on both), `BACKEND_URL` (dashboard) and `DASHBOARD_URL` (backend) on Railway

### Buffer (1 day)

- [ ] Fix whatever broke in the smoke test
- [ ] Rehearse the demo 3 times with a timer

---

## 7. Testing checklist

- [ ] `pytest` green: reconcile, parsing fixtures, price match, router
- [ ] Parsed totals match statement totals for every fixture
- [ ] Re-uploading the same statement creates no duplicates
- [ ] Voice note with an unknown item asks for clarification instead of guessing
- [ ] Alert text always contains the engine's exact leakage figure
- [ ] No alert text contains a staff name
- [ ] Webhook rejects bad signatures
- [ ] Bot replies within 10 seconds for text, 30 seconds for statements (send "Working on it..." first for slow jobs)

---

## 8. Demo script (about 3 minutes)

1. Problem (30 s): shop owner in Minna takes Moniepoint, OPay transfers and cash. The statement shows money in but not what sold or what walked out.
2. Setup (30 s): send shelf photo -> opening counts. Send Pidgin voice note "I buy 20 carton Indomie, 10 crate Coke" -> restock confirmed.
3. A week passes (30 s): forward statement PDF and the cash counts, send new shelf photo.
4. Reveal (45 s): bot sends "₦84,000 of goods left the shop this week without matching payment. Most of the gap is drinks, mostly on Wednesday." Open dashboard.
5. Ask StockBook (30 s): "Wetin dey finish?" -> low-stock list with reorder suggestion.
6. Why it wins (15 s): works with any POS, no checkout change, clean data becomes a route to credit.

---

## 9. Claude Code kickoff prompts (use one per phase)

Paste these into Claude Code in the repo root. Each assumes `CLAUDE.md` and `TODO.md` exist.

**Phase 0 + 1**
```
Read CLAUDE.md and TODO.md. Implement Phase 0 (repo scaffolding only) and Phase 1 in backend/.
Use the repo layout and data model in TODO.md exactly. Build the channel adapter interface first,
then the WhatsApp webhook (verify, signature check, parse, media download, send text), then Telegram
with the same interface. Add the seed script. Write tests for the router and webhook verification.
Tick the boxes in TODO.md as you finish each task. Stop and show me how to run it locally with ngrok.
```

**Phase 2**
```
Read CLAUDE.md and TODO.md. Implement Phase 2. Start with statement parsing using the fixtures in
backend/tests/fixtures (ask me for them if missing). Rules first, LLM fallback second, then the totals
check. Then restocks (whisper + parser + confirmation flow), shelf counts, and cash counts.
Every AI-extracted row must store confidence and source_ref. Write tests against the fixtures.
Tick boxes in TODO.md as you go.
```

**Phase 3**
```
Read CLAUDE.md and TODO.md. Implement Phase 3. Write reconcile.py as pure, fully tested functions
first, with hand-computed test cases. Then reports.py, alert wording with the number-validation
fallback, the weekly report job, and the Ask StockBook agent tool loop with the tools listed.
The LLM must never compute numbers that appear in replies. Tick boxes in TODO.md as you go.
```

**Phase 4**
```
Read CLAUDE.md and TODO.md. Implement Phase 4: the Next.js dashboard in dashboard/ (read-only,
reads from Neon), the demo week seed with exactly one planted gap, demo/script.md, and deploy
configs for Render and Vercel. Then walk me through deploying and pointing the WhatsApp webhook
at production.
```

---

## 10. Post-hackathon (do not build now)

- Mono Connect bank linking for automatic transaction sync
- More statement parsers (Palmpay, Kuda, Access, Zenith, First Bank)
- Multi-shop plans and combined view
- Lender data feed with explicit owner consent
- Supplier digital invoices into the restock log
- Data deletion on request, name redaction, privacy policy
- Pilot with 5 to 10 shops in Minna and measure average leakage as a share of sales
