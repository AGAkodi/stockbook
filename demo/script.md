# StockBook demo script (about 3 minutes)

Shop: **Mama Ngozi Provisions, Minna**. Channel: **Telegram** (WhatsApp adapter is built but parked).
Two phones: the **owner** phone and the **staff** phone, both already linked to the bot.

> The figures below come from the engine at the current **draft** prices (`PRICES_CONFIRMED=False`
> in `backend/app/seed.py`). After you confirm real prices, re-run the seed and replace every ₦ figure
> here with what the seed prints. Never quote a number the engine didn't produce.

## Before the demo (do this on demo day, not the night before)

1. Re-seed the demo week **on the day**:
   ```
   cd backend
   python -m app.seed --demo-week --yes
   ```
   It rebuilds the seven days before *today* and prints the planted gap (now ₦19,200: 1 crate of
   Coke + 1 crate of Fanta missing on Wednesday). It also resets the Wednesday alert to "not sent".
   **Why on the day:** the 21:30 evening sweep sends any unsent gap alert. Seed the night before and
   the reveal goes out at 21:30, before anyone is watching. If the demo is after 21:30, re-seed less
   than 30 minutes before you go on.
2. Open the dashboard and sign in. Note the **In stock** figures for Coca-Cola and Indomie.
3. Put a shelf on camera (or a printed photo) that shows Coca-Cola, Fanta and Indomie, with counts
   that **match the dashboard's In stock column**. A count that doesn't match creates a second gap,
   from Saturday night to now, and the bot will report that too.
4. Make sure only **one** copy of the bot is running (production *or* your laptop). Two copies
   polling the same Telegram bot fight over messages.
5. Backup: the recorded video (owner's job) and the dashboard open in a second tab.

## The run

### 1. Problem (30 s), talking only
"Mama Ngozi takes Moniepoint card payments, transfers and cash. Her Moniepoint statement shows money
in. It doesn't show what sold, or what walked out of the shop. She finds out at the end of the month,
when the money is short and nobody knows why."

### 2. Setup (30 s), staff phone
- Send a **Pidgin voice note**: *"I don collect 20 carton Indomie and 10 crate Coke."*
- The bot replies with what it understood (*"I logged: … Reply 1 to confirm, 2 to fix"*). Reply **1**.
- Say: "Voice notes and receipt photos become restocks. Nothing counts until a person confirms it."

> This live restock adds stock after Saturday's count. If you also send the shelf photo in step 4,
> photograph the shelf *after* adding those goods, or skip this step and show the voice note from the
> backup video.

### 3. A week passes (30 s), dashboard
- Open the dashboard. Show the **ledger timeline**: a week of restocks, shelf counts, nightly cash
  counts and Moniepoint payments (the "Demo data" badge is visible on purpose).
- Optional live: forward a statement file from the staff phone (a real export only, never a made-up
  one). The bot says "Working on it..." then gives a summary, or politely refuses if the totals don't
  add up.

### 4. Reveal (45 s), staff phone, then the owner phone
- Staff sends the **shelf photo**. The bot reads it and lists the counts.
  - If a count is wrong, correct it in plain text, e.g. `Coke 191`.
- Staff replies **ok**.
- The **owner phone** receives:
  > StockBook check, Tue 8 Dec 8pm to Wed 9 Dec 8pm: about ₦19,200 of stock left the shelves with no
  > matching payment or cash. Most of the stock that moved was drinks and provisions. Worth a look.

  (Dates move with the seed day. The wording may be a model rewrite, but it is checked to contain the
  exact engine figure and nothing else. If the check fails, this fixed text is sent instead.)
- Point at the dashboard: the **₦19,200** headline, the single red **Wednesday** bar, and the
  "What moved in the gap window" chart with drinks at the top.
- Say: "It names a time window and a category. It never names a person."

### 5. Ask StockBook (30 s), owner phone
- *"Wetin dey finish?"* → Fanta (0 left) and Peak Milk (about 1 day).
- Optional: type **report** → the weekly summary.
- Say: "Every number comes from the database. The AI only writes the sentence around it."

### 6. Why it wins (15 s)
"Works with any POS, no change at the till, and a month of clean, reconciled records is exactly
what a lender asks for before giving a small shop credit."

## If something breaks

| Problem | Do this |
|---|---|
| Bot silent | Check the backend logs; make sure only one bot copy is running. Fall back to the video. |
| Vision misreads the shelf | Correct by text (`Coke 191`), then **ok**. |
| Alert already went out | Re-seed (`--demo-week --yes`), then repeat step 4. |
| Groq rate limit (429) | The bot replies "try again"; wait 60 s. The vision model allows about 7,000 input tokens a minute. |
| Dashboard login fails | Check `DASHBOARD_USER` / `DASHBOARD_PASSWORD` in Vercel env vars. |
