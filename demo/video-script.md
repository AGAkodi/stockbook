# StockBook demo video script (2:00 max)

One video that tells the problem, shows the solution, and walks through every feature: sign up,
sign in, shelf photo, voice-note restock, receipt photo, cash count, statement upload, the gap
alert, the dashboard, asking in Pidgin, the weekly report and team management.

The live pitch script is in [script.md](script.md). This file is for the recorded video.

**Voiceover length:** about 225 words, roughly 1:45 at a calm pace, which leaves room for the
end card. If a take runs long, drop the receipt-photo cut and the dashboard cut in the Ask scene
first.

**Who's on screen**
- **Owner phone:** Telegram, logged in as the demo shop's owner number (`DEMO_SHOP_PHONE`).
- **Staff phone:** Telegram, logged in as the demo staff number (`DEMO_STAFF_PHONE`).
- **Laptop:** the dashboard at https://dashboard-production-d3503d4b.up.railway.app.
- **Sign-up phone:** a third number that is **not** already a StockBook owner, used only for the
  sign-up scene.

---

## Scene by scene

| Time | What's on screen | Voiceover |
|---|---|---|
| **0:00 to 0:14** | **The problem.** Close shots of a provisions shop: the shelf, a POS terminal, cash going into a drawer. Text on screen: *"Card. Transfer. Cash."*, then *"Where did the stock go?"* | "A Nigerian shop takes card, transfer and cash all day. The statement shows money in, not what sold or what walked out. Owners find the gap at month end." |
| **0:14 to 0:24** | **The solution.** Landing page hero, slow scroll down to "How it works". Logo on screen. | "StockBook is a stock keeper in your chat. Staff send photos and voice notes. StockBook checks stock against money and tells you, in naira, what's missing." |
| **0:24 to 0:38** | **Sign up.** Laptop: click **Set up your shop**. Type the shop name, your name and phone, and add one staff number. Submit, and the done page appears. Cut to the sign-up phone: open the bot, tap **Start**, then **Share my phone number**. | "Setting up takes a minute. Sign up with your shop name and phone number, and add your staff. Then open StockBook on Telegram and share your number once." |
| **0:38 to 0:48** | **Sign in.** Laptop: **Sign in**, type the owner number, then **Send my code**. Cut to the owner phone: *"Your StockBook sign-in code is …"*. Type the code, and the dashboard opens. | "There are no passwords. To sign in, StockBook sends a one-time code to your chat." |
| **0:48 to 0:57** | **Shelf photo.** Staff phone: send a shelf photo. The bot lists the counts. Reply **ok**. | "At closing, staff photograph the shelf. StockBook counts it. Fix any number by typing it." |
| **0:57 to 1:07** | **Restock by voice.** Staff phone: send a Pidgin voice note, *"I don collect 20 carton Indomie and 10 crate Coke."* The bot replies *"I logged: … Reply 1 to confirm, 2 to fix."* Reply **1**. Quick cut: a supplier receipt photo gets the same *"Reply 1"* reply. | "New goods come in by voice note or a photo of the supplier's receipt, in English or Pidgin. Nothing counts until someone confirms it." |
| **1:07 to 1:13** | **Cash.** Staff phone: send `cash 45000`. The bot confirms. | "Every evening, the day's cash. StockBook sends a reminder at eight." |
| **1:13 to 1:22** | **Statement.** Staff phone: forward a Moniepoint statement PDF. The bot says *"Working on it..."*, then sends the summary. | "Forward the POS or bank statement you already get. StockBook checks the totals add up before it saves anything." |
| **1:22 to 1:38** | **The alert.** Owner phone gets the alert: *"…about ₦19,200 of stock left the shelves with no matching payment or cash. Most of the stock that moved was drinks…"*. Cut to the dashboard **Overview**: the ₦19,200 headline, the red **Wednesday** bar and the "what moved" chart with drinks on top. | "Then the owner gets this: nineteen thousand two hundred naira of drinks left on Wednesday with no payment. It names a time and a category, never a person." |
| **1:38 to 1:50** | **Ask, report, team.** Owner phone: type *"Wetin dey finish?"* The bot replies with Fanta and Peak Milk. Then type `report` to get the weekly summary. Then `add Musa 0803 123 4567`, and the bot confirms. Quick laptop cut: the dashboard's **Stock** and **Ledger** sections, then the **Team** page. | "Ask anything in English or Pidgin. Get your weekly report, and add or remove staff right from the chat or the dashboard." |
| **1:50 to 2:00** | **Close.** End card with the StockBook logo on the cloud sky, the dashboard address and the Telegram bot name. | "Every number comes from your records, never from the AI. StockBook: know where your stock goes." |

---

## Features covered

| Feature | Scene |
|---|---|
| Self-service sign-up and adding staff | Sign up (0:24) |
| Linking a phone on Telegram | Sign up (0:24) |
| Passwordless sign-in with a code from the bot | Sign in (0:38) |
| Shelf photo count and correction | Shelf photo (0:48) |
| Voice-note restock in Pidgin, confirm with 1 | Restock (0:57) |
| Receipt photo restock | Restock (0:57), quick cut |
| Daily cash count and the 8pm reminder | Cash (1:07) |
| Statement upload with a totals check | Statement (1:13) |
| Leakage alert by time window and category, no names | Alert (1:22) |
| Dashboard Overview (with Stock and Ledger) and Team | Alert (1:22) and Ask (1:38) |
| Questions in English and Pidgin | Ask (1:38) |
| Weekly report | Ask (1:38) |
| Team management from the chat | Ask (1:38) |

---

## Before you record

1. **Re-seed the demo week on the day you record**, from `backend/`:
   ```
   python -m app.seed --demo-week --yes
   ```
   It prints the planted gap. It should say **₦19,200**. If it prints a different figure, use that
   one in the alert scene and voiceover. Never say a number the app didn't produce.
2. **Record the alert scene before 9:30pm.** The evening check sends any unsent alert at 21:30. If
   you record later, re-seed less than 30 minutes before the alert scene.
3. **Shelf photo:** the counts in the photo should match the **In stock** column on the dashboard
   for Coke, Fanta and Indomie. A mismatch creates a second, real gap.
4. **Statement:** use a real Moniepoint export with names removed. Don't film a made-up one.
5. **Only one bot running:** the Railway backend. Don't run the backend on your laptop while
   recording.
6. **Sign-up phone:** the number must not already own a shop. Afterwards, tell me and I'll delete
   the test shop so it doesn't clutter the data.
7. Check *"Wetin dey finish?"* once before recording. With the seeded week it should name Fanta and
   Peak Milk. If it names something else, say what it names.

## Recording tips

- Record each scene as its own clip, then cut them together. The phone scenes are easier to record
  with the phone's own screen recorder.
- Speed up the waiting parts (2x on "Working on it...", and while the code arrives). Don't cut away
  from them, because the real reply is the proof.
- Zoom in on the bot replies so the naira figures can be read on a phone screen.
- Add subtitles. Many people watch muted, and the Pidgin voice note needs them.
