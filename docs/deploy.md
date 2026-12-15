# Deploying StockBook

Three pieces:

| Piece | Where | Why |
|---|---|---|
| Postgres + media | Neon (already live) | Nothing to deploy. Migrations run on backend start. |
| Backend (bot, scheduler) | **Railway** (recommended) or Render (paid) | Must stay awake: it long-polls Telegram and runs the 20:00 / 21:30 / Sunday jobs in-process. |
| Dashboard | Vercel | Read-only Next.js app over the same Neon database. |

**Only one copy of the backend may run at a time.** Two copies polling the same Telegram bot steal
each other's messages, and both would send the scheduled alerts. Stop the local bot (`uvicorn` in your
terminal) before the production one starts, and keep `numReplicas` at 1.

## 1. Backend on Railway

Config is in `backend/railway.json`. Start command: `alembic upgrade head && uvicorn ...`, health check
`/health`, 1 replica.

1. Push the repo to GitHub (private is fine).
2. Railway → New Project → Deploy from GitHub repo → pick the repo.
3. Service → Settings → **Root Directory** = `backend`. Railway picks up `railway.json` and
   `.python-version` (3.12).
4. Service → Variables. Add these (copy the values from `backend/.env`):
   - `APP_ENV=prod` (the app refuses to start if a required key is missing)
   - `TIMEZONE=Africa/Lagos`
   - `CHANNEL=telegram`
   - `DATABASE_URL` (Neon pooled), `DATABASE_URL_DIRECT` (Neon direct, used by Alembic)
   - `GROQ_API_KEY`; optionally `MODEL_SMART`, `MODEL_FAST`, `MODEL_VISION`, `WHISPER_MODEL`
   - `TELEGRAM_BOT_TOKEN`
   - `S3_ENDPOINT`, `S3_REGION`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`
   - `DEMO_SHOP_PHONE`, `DEMO_STAFF_PHONE` (only used by the seed script)
   - `SESSION_SECRET` and `DASHBOARD_API_KEY`: 32+ random characters each, the **same values** as the
     dashboard's. Without them sign-up and sign-in return "not set up"
   - `DASHBOARD_URL`: the dashboard's public address, so the bot can point new people to sign-up
5. Deploy. Logs should show `Telegram polling started` and three scheduler jobs.
   Settings → Networking → Generate Domain, then open `https://<domain>/health` → `{"status":"ok","env":"prod","channel":"telegram"}`.

Render instead: `render.yaml` at the repo root (Blueprint). It uses the `starter` plan, because free
web services sleep and the bot would stop answering. Fill in the `sync: false` values in the dashboard.

## 2. Dashboard on Vercel

1. Vercel → Add New → Project → import the same repo.
2. **Root Directory** = `dashboard`. The framework is detected as Next.js; keep the default build.
3. Environment variables (see `dashboard/.env.example`):
   - `DATABASE_URL`: Neon **pooled** URL. The dashboard only reads. For extra safety, create a
     read-only Neon role and use its URL here.
   - `BACKEND_URL`: the backend's public address. Sign-up, sign-in codes and team changes go
     through it; the dashboard itself never writes to the database.
   - `SESSION_SECRET`, `DASHBOARD_API_KEY`: the same values as the backend's. Changing the secret
     signs everyone out.
   - `DASHBOARD_USER`, `DASHBOARD_PASSWORD` (optional): a view-only demo login for judges. Leave
     the password empty to hide it.
   - `DASHBOARD_SHOP_NAME` (optional): defaults to the first shop.
4. Deploy, open the URL, sign in, and check it shows the same ₦ headline as the bot's `report`.
   Owners sign in with their phone and the code the bot sends them; they must have shared their
   number with the bot once.

## 3. Smoke test (from a real phone, on production)

1. Stop the local bot. Confirm the Railway logs show polling.
2. Staff phone: `cash 45k` → "Cash for … ₦45,000 logged."
3. Staff phone: Pidgin voice note restock → reply `1` → confirmed.
4. Owner phone: `Wetin dey finish?` → low-stock answer with real figures.
5. Owner phone: `report` → weekly summary.
6. Dashboard: the timeline shows the new cash and restock rows.
7. Then re-seed for the demo (`python -m app.seed --demo-week --yes`, run locally against Neon)
   on demo day. See `demo/script.md`.

If any step fails, fix it before the demo (TODO Phase 4: "Fix whatever broke in the smoke test").
