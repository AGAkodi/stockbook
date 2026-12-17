# StockBook dashboard

Next.js 15 app for shop owners: the landing page, sign-up, code sign-in, the week's overview (the gap, expected sales, money recorded, stock and ledger) and the team page.

It reads the shared Neon database directly and never writes to it: sign-up, sign-in codes and team changes go through the backend API (`BACKEND_URL`, authenticated with `DASHBOARD_API_KEY`).

```bash
cp .env.example .env.local   # fill in DATABASE_URL, BACKEND_URL, SESSION_SECRET, DASHBOARD_API_KEY
npm install
npm run dev                  # http://localhost:3000
npm run lint
```

`DASHBOARD_USER` and `DASHBOARD_PASSWORD` turn on a view-only demo login. Deployment: see `../docs/deploy.md`.
