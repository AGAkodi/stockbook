# StockBook explainer video script (about 8 minutes)

The full story: the problem and the research behind it, why existing tools don't fix it, how
StockBook works, a walk through every feature from sign-up to the weekly report, the rules that
keep it fair, and where it goes next.

For a short version, see [video-script.md](video-script.md) (2 minutes). For the live pitch, see
[script.md](script.md).

**Length:** about 980 words of voiceover, around 7:55 at a calm pace with short pauses. Each chapter stands on its
own, so you can also cut chapters into short clips for social media.

**On screen:** the owner phone and the staff phone (Telegram), the dashboard at
https://dashboard-production-d3503d4b.up.railway.app, and a third phone for the sign-up chapter.
The setup checklist is at the bottom.

**Every figure in this script comes from the brief's sources or from the app itself.** Show the
source line on screen whenever a research figure appears.

---

## Chapter 1. Cold open (0:00 to 0:20)

**On screen:** A busy provisions shop at closing time. The owner is looking at a Moniepoint
statement on her phone, frowning. Text: *"The money is not adding up."*

**Voiceover:**
"Every month, thousands of Nigerian shop owners say the same thing: the money is not adding up.
They can see the money that came in. What they can't see is the stock that went out. That's the
gap StockBook closes."

---

## Chapter 2. The problem (0:20 to 1:39)

**On screen:** Statement close-up: a line reading *"₦7,500 from Chidi O."* Then three quick
graphics, one per blind spot. Then the research figures with sources.

**Voiceover:**
"A typical provisions shop gets paid three ways at once: a POS terminal, bank transfers and cash.
At the end of the month, the only record is the statement, and a statement lists amounts, never
items. Seven thousand five hundred naira could be three crates of malt or one bag of rice.

That leaves blind spots. Cash never shows on a statement, so cash that goes missing leaves no
trace. A customer can be asked to pay into the wrong account. And an owner who travels to restock,
or runs a second shop, can't watch the counter all day.

This isn't a small problem. Nigeria has around forty million small businesses. Payment terminals
grew from about a hundred and fifty-six thousand in 2017 to over eight million. But about half of
what informal businesses sell is still paid in cash. And while almost every small business has a
bank account, only about one in five can get a loan, often because its records can't be trusted."

**On-screen figures and sources:**

| Figure | Source |
|---|---|
| 39.7m to 44m MSMEs in Nigeria | BusinessDay, citing SMEDAN |
| POS terminals: about 156,000 (2017) to 8.4m (2025) | Intelpoint, NIBSS data |
| Informal sales: 51% cash, 39% transfers, 9% cards | Moniepoint Informal Economy Report 2025 |
| 94.8% of SMEs bank, 20.2% have access to bank loans | World Bank Enterprise Survey 2025, via BusinessDay |

---

## Chapter 3. Why today's tools don't fix it (1:39 to 2:05)

**On screen:** An exercise book, a CCTV screen, then a generic inventory app with a "scan every
item" screen. A queue of customers at one busy counter.

**Voiceover:**
"Today, owners rely on an exercise book, CCTV, or an inventory app that expects every sale to be
keyed in at the till. In a busy shop with one salesgirl and a queue, that breaks down within a
week. And tools tied to one payment provider only see that provider's money."

---

## Chapter 4. Meet StockBook (2:05 to 2:37)

**On screen:** Landing page hero, then a simple animated equation:
*stock at the start + stock bought − stock left = what was sold*, then *what was sold × price*
next to *card + transfers + cash*. The difference lights up orange.

**Voiceover:**
"StockBook is a stock keeper that lives in your chat. It doesn't track every sale. It tracks what
came into the shop and what's left on the shelf, so it knows what should have been sold. Then it
adds up the money that actually came in, from statements and from cash. If the two don't match,
StockBook tells you how much, in naira, and when."

---

## Chapter 5. Getting started (2:37 to 3:14)

**On screen, in order:**
1. Dashboard: click **Set up your shop**. Fill in the shop name, owner name and phone, and add a
   staff member. Submit, and the "You're set up" page appears.
2. Sign-up phone: open the bot, tap **Start**, then **Share my phone number**. The bot replies *"Thanks! You're now
   linked to …"* with the shop's name.
3. Laptop: **Sign in**, type the owner number, then **Send my code**.
4. Owner phone: *"Your StockBook sign-in code is … It works for 10 minutes."*
5. Laptop: type the code, and the dashboard opens.

**Voiceover:**
"Setting up takes a minute. Sign up with your shop name and phone number, and add your staff. Then
open StockBook on Telegram and tap share my phone number. That's how StockBook knows who's who:
the owner gets the reports, staff send the updates.

Signing in has no password to forget. Enter your number and StockBook sends a one-time code to
your chat. It works once, for ten minutes, and too many wrong tries cancel it."

---

## Chapter 6. A day at the shop (3:14 to 4:46)

**On screen, in order:**
1. **Shelf photo.** Staff phone: photo of the shelf. The bot lists the counts, with "not sure"
   next to any it's unsure of. Staff type `Fanta 7`, then **ok**.
2. **Restock by voice.** Staff phone: Pidgin voice note, *"I don collect 20 carton Indomie and 10
   crate Coke."* The bot replies *"I logged: 20 carton Indomie Chicken 70g (800 pcs), 10 crate
   Coca-Cola 35cl glass (240 pcs) … Reply 1 to confirm, 2 to fix."* Reply **1**.
3. **Receipt photo.** A supplier receipt photo. The same confirm step.
4. **New item.** A voice note mentions an item that isn't on the list. The bot asks its price and
   pack size before adding it.
5. **Cash.** At 8pm the reminder arrives. Staff send `cash 45000`. The bot confirms.
6. **Statement.** Staff forward a Moniepoint PDF. The bot replies "Working on it...", then sends
   the summary of sales, transfers and supplier payments.

**Voiceover:**
"Here's what a day looks like. At closing, staff take one photo of the shelf. StockBook counts
each item and marks the ones it isn't sure of. If a number is wrong, they just type the right one.

When goods arrive, they send a voice note, in English or Pidgin, or a photo of the supplier's
receipt. StockBook works out the items and converts cartons and crates into pieces. Nothing counts
until someone replies one to confirm. If an item is new, StockBook asks for its price instead of
guessing.

Every evening, StockBook reminds staff to send the day's cash. It's one short message, and it
matters: about half of sales are cash.

And the statements you already get from Moniepoint, OPay, Palmpay or your bank, you just forward
them, as a PDF, a CSV or an Excel file. StockBook sorts every credit into sales, personal transfers
or refunds, and every debit into supplier payments, withdrawals or expenses. It checks its totals
against the statement's own totals, and if they're off by more than half a percent, it saves
nothing and asks for a clearer file. Send the same statement twice, and nothing is counted twice."

---

## Chapter 7. The check (4:46 to 6:06)

**On screen:** Owner phone receives the alert:
> *StockBook check, Tue 8pm to Wed 8pm: about ₦19,200 of stock left the shelves with no matching
> payment or cash. Most of the stock that moved was drinks. Worth a look.*

Cut to the dashboard **Overview**: the ₦19,200 headline, the week chart with one red Wednesday bar,
and the "what moved in the gap window" chart with drinks on top. Hold on the "give or take" figure.

**Voiceover:**
"Every time the shelf is counted, StockBook runs the check. It works out what should have been
sold between the two counts, adds up the card payments, transfers and cash for that window, and
compares them.

When money is missing, the owner gets a message like this one: about nineteen thousand two hundred
naira of drinks left the shelves on Wednesday with no payment to match.

Notice what it says, and what it doesn't. It names a time window and a category of goods. It
never names a person. The owner now knows exactly which day to look at, instead of suspecting
everyone for a whole month.

StockBook is also honest about what it doesn't know. Every figure comes with a give-or-take range.
A day with no cash count widens that range, rather than being counted as zero. And if the shelf
has more stock than the records explain, StockBook doesn't call it a profit. It says the data
needs checking, because a restock was probably never logged."

---

## Chapter 8. The dashboard (6:06 to 6:38)

**On screen:** Scroll through the dashboard: the headline, the week chart, the **Stock** table with
days left per item, the **Ledger** timeline of restocks, counts, cash and payments, then the
**Team** page.

**Voiceover:**
"For owners who want the detail, there's a dashboard. The week at a glance, the gap by day and by
category, stock on hand with how many days each item will last, and a ledger of every restock,
count, cash entry and payment, each one traced back to the photo, voice note or statement it came
from. Each owner sees only their own shop."

---

## Chapter 9. Ask StockBook, reports and team (6:38 to 7:06)

**On screen, in order:**
1. Owner phone: *"Wetin dey finish?"* The bot replies with Fanta and Peak Milk.
2. *"How much I sell this week?"* The bot replies with the total from the records.
3. `report` gives the weekly summary. A caption says it also arrives every Sunday at 7pm.
4. `add Musa 0803 123 4567`, then `team`, then `remove Musa`.

**Voiceover:**
"You can also just ask, in English or Pidgin. Wetin dey finish. What sold most this week. How much
came in. The answers come straight from your records.

Type report for the week's figures. It also arrives by itself every Sunday evening. And you can
add or remove staff right from the chat, or from the dashboard."

---

## Chapter 10. The rules StockBook keeps (7:06 to 7:29)

**On screen:** Three short statements, one at a time, over the dashboard:
1. *Numbers come from your records, never from the AI.*
2. *Nothing counts until a person confirms it.*
3. *Gaps are described by time and category, never by person.*

**Voiceover:**
"Three rules sit underneath all of this. Every number comes from your records, worked out in code.
The AI reads photos and voice notes and writes the message, but it never invents a figure. Nothing
counts until a person confirms it. And StockBook never accuses anyone."

---

## Chapter 11. Why it matters (7:29 to 7:50)

**On screen:** Montage: different shop types (provisions, pharmacy, phone shop, drinks depot),
the Moniepoint, OPay and bank statements side by side, then a lender reviewing a clean monthly
summary.

**Voiceover:**
"StockBook works with any payment provider, needs no new hardware, and changes nothing at the
till. And a month of clean stock and cash records is exactly what a lender needs to see before
offering a small shop credit to restock."

---

## Chapter 12. Close (7:50 to 7:55)

**On screen:** The StockBook logo on the cloud sky, the dashboard address, and the Telegram bot
@infostockbookbot.

**Voiceover:**
"StockBook. Know where your stock goes."

---

## Features covered

| Feature | Chapter |
|---|---|
| Self-service sign-up and adding staff | 5 |
| Linking a phone on Telegram, owner and staff roles | 5 |
| Passwordless sign-in: one-time code, 10 minutes, limited tries | 5 |
| Shelf photo count, unsure counts marked, correction by text | 6 |
| Voice-note restock in English or Pidgin, pack conversion, confirm with 1 | 6 |
| Receipt photo restock | 6 |
| New items: asks for price and pack size | 6 |
| Daily cash count and the 8pm reminder | 6 |
| Statements: PDF, CSV and Excel, sorting, 0.5% totals check, no double counting | 6 |
| The check after each shelf count | 7 |
| Gap alert by time window and category, never naming a person | 7 |
| Give-or-take range, missing cash days, "data needs checking" | 7 |
| Dashboard: headline, week chart, gap by category, stock, ledger, provenance | 8 |
| One shop per owner login | 8 |
| Questions in English and Pidgin | 9 |
| Weekly report on demand and every Sunday | 9 |
| Team management from the chat and the dashboard | 9 |

---

## Before you record

1. **Re-seed the demo week on the day you record**, from `backend/`:
   ```
   python -m app.seed --demo-week --yes
   ```
   It prints the planted gap. It should be **₦19,200**. If it prints a different figure, use that
   one everywhere in chapter 7. Never say a number the app didn't produce.
2. **Record chapter 7 before 9:30pm.** The evening check sends any unsent alert at 21:30. If you
   record later, re-seed less than 30 minutes before.
3. **Shelf photo counts** should match the dashboard's **In stock** column for Coke, Fanta and
   Indomie, or the app will find a second, real gap.
4. **Record the restock in chapter 6 after the alert scene,** or photograph the shelf after adding
   those goods. A restock logged after the last count changes what the next count expects.
5. **Statement:** a real Moniepoint export with names removed. Never a made-up file.
6. **New-item scene:** say an item that isn't on the 100-item list (for example "Pringles"). Reply
   **skip** afterwards if you don't want it added to the demo shop.
7. **Chapter 9 questions:** try each one once before recording, and use the answers the bot gives.
8. **Sign-up phone:** a number that doesn't already own a shop. Tell me afterwards and I'll delete
   the test shop.
9. **Only one bot running:** the Railway backend. Don't start the backend on your laptop.

## Recording tips

- Record each chapter separately. The voiceover is easier to re-take chapter by chapter.
- Speed up the waiting (the code arriving, "Working on it...") instead of cutting it out. The real
  reply is the proof.
- Zoom in on the bot replies so naira figures are readable.
- Add subtitles throughout, and a translation under the Pidgin lines.
- Show each research source as a small caption while its figure is on screen.
