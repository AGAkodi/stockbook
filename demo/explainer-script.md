# StockBook explainer video script (2:00 max)

The explainer: the problem and the research behind it, the idea, and every feature from sign-up
to the weekly report, in under two minutes. The demo walkthrough is in
[video-script.md](video-script.md) (also under two minutes). The live pitch is in
[script.md](script.md).

**Length:** 232 words of voiceover, about 1:47 at a calm pace and 1:56 read slowly. Leave a beat
between scenes. If a take runs long, shorten the on-screen holds, not the voiceover.

**On screen:** the owner phone and the staff phone (Telegram), the dashboard at
https://dashboard-production-d3503d4b.up.railway.app, and a third phone for sign-up.

| Time | On screen | Voiceover |
|---|---|---|
| **0:00 to 0:20** | **The problem.** A busy shop counter: POS terminal, a transfer alert, cash into a drawer. Then a statement close-up: *"₦7,500 from Chidi O."* Captions with sources: *"~40m small businesses"*, *"51% of informal sales are cash"*. | "Nigeria has about forty million small businesses, and half of what they sell is paid in cash. Their statements show money in, never items. So when stock walks out, owners find out at month end, if at all." |
| **0:20 to 0:36** | **The idea.** Landing page hero, then a simple animation: *stock in − stock left = what sold*, next to *card + transfers + cash*. The difference glows orange: *"the gap"*. | "StockBook is a stock keeper in your chat. It tracks what came in and what's left on the shelf, works out what should have sold, and checks that against the money. The difference is your gap, in naira." |
| **0:36 to 0:50** | **Sign up and sign in.** Laptop: **Set up your shop**, add a staff number. Sign-up phone: **Start**, then **Share my phone number**. Laptop: **Sign in**, then **Send my code**. Owner phone: the code arrives. The dashboard opens. | "Sign up with your shop and staff numbers, then share your number with the StockBook bot on Telegram. No passwords: you sign in with a one-time code sent to your chat." |
| **0:50 to 1:20** | **A day at the shop**, quick cuts on the staff phone: a shelf photo and its counts, then `Fanta 7`, then **ok**. A Pidgin voice note, *"I don collect 20 carton Indomie"*, then *"Reply 1 to confirm"*, then **1**. A receipt photo. The 8pm reminder, then `cash 45000`. A Moniepoint PDF forwarded, then "Working on it...", then the summary. | "At closing, staff photograph the shelf and StockBook counts it. New stock comes by voice note or receipt photo, in English or Pidgin, and counts only once someone confirms. Every evening, staff send the day's cash. Forward your Moniepoint, OPay or bank statement, and StockBook checks its totals and never counts it twice." |
| **1:20 to 1:38** | **The check.** Owner phone: the alert, *"about ₦19,200 of stock left the shelves with no matching payment or cash. Most of the stock that moved was drinks."* Dashboard: the ₦19,200 headline and the red Wednesday bar. | "After each count, StockBook runs the check. Here, nineteen thousand two hundred naira of drinks left on Wednesday with no payment. It names a time and a category, never a person." |
| **1:38 to 1:50** | **Ask, report, team.** Owner phone: *"Wetin dey finish?"*, then the answer. `report`, then the weekly summary. `add Musa 0803 123 4567`. Laptop: the Stock, Ledger and Team sections. | "Ask in English or Pidgin, get a weekly report every Sunday, and manage your staff from the chat or the dashboard." |
| **1:50 to 2:00** | **Close.** Three lines appear one at a time: *Numbers from your records. Confirmed before counted. Never names a person.* Then the logo on the cloud sky, the dashboard address and @infostockbookbot. | "Every number comes from your records, never the AI. Any POS, no new hardware. StockBook: know where your stock goes." |

## Features covered

| Feature | Scene |
|---|---|
| Sign-up with staff numbers, phone linking on Telegram | 0:36 |
| Passwordless sign-in with a one-time code | 0:36 |
| Shelf photo count and text correction | 0:50 |
| Voice-note restock in English or Pidgin, confirm with 1 | 0:50 |
| Receipt photo restock | 0:50 |
| Daily cash count and the 8pm reminder | 0:50 |
| Statement upload, totals check, no double counting | 0:50 |
| The check and the gap alert, by time and category, never naming a person | 1:20 |
| Dashboard: headline, week chart, stock, ledger, team | 1:20 and 1:38 |
| Questions in English and Pidgin | 1:38 |
| Weekly report (on demand and every Sunday) | 1:38 |
| Team management from the chat and the dashboard | 1:38 |

## Research captions

Show the source in small type while each figure is on screen.

| Caption | Source |
|---|---|
| ~40m small businesses (39.7m to 44m) | BusinessDay, citing SMEDAN |
| 51% of informal sales are cash (39% transfers, 9% cards) | Moniepoint Informal Economy Report 2025 |

## Before you record

1. Re-seed the demo week on the day you record, from `backend/`:
   `python -m app.seed --demo-week --yes`. It should print a gap of **₦19,200**. If it prints a
   different figure, say that one instead.
2. Record the alert scene before 9:30pm, when the evening check sends any unsent alert.
3. Shelf-photo counts should match the dashboard's **In stock** column for Coke, Fanta and Indomie.
4. Record the voice-note restock after the alert scene, so it doesn't change what the count
   expects.
5. Use a real statement export with names removed, never a made-up one.
6. Use a sign-up number that doesn't already own a shop. Tell me afterwards and I'll delete the
   test shop.
7. Only the Railway backend should be running. Don't start the backend on your laptop.
8. Speed up the waiting parts instead of cutting them, and add subtitles, with a translation
   under the Pidgin lines.
