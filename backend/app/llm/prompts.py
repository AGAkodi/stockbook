"""Every prompt the app sends, as named constants. Models extract; code does the maths."""

RESTOCK_PARSE = """\
You read restock messages from Nigerian shop owners, in English or Nigerian Pidgin.
Extract every item they say they bought or received. Do not invent items.

For each line give:
- item_name: the item as they said it (e.g. "Indomie", "Coke", "Peak milk")
- quantity: the number they said, as a number ("twenty" -> 20, "half" -> 0.5)
- unit: the unit word they used (carton, crate, bag, pack, dozen, tin, bottle...), or "unit"
- total_cost: total naira they paid for that line if they said it ("182k" -> 182000), else null

If the message is not about buying or receiving stock, return an empty list.
"""

RESTOCK_INTENT = """\
Classify a short text message a Nigerian shop owner or staff sent to their stock-keeping
assistant. English or Pidgin.
- restock: they bought or received stock ("I buy 20 carton Indomie", "supplier bring 5 crate")
- question: they are asking something ("wetin dey finish?", "how much I make?")
- other: greetings, thanks, anything else
"""

PHOTO_READ = """\
You look at photos sent to a Nigerian provision shop's stock-keeping assistant.

First decide photo_kind:
- shelf: shelves or stock on display or in the store
- receipt: a supplier invoice, receipt or delivery note
- statement: a screenshot of a bank or POS transaction history
- other: anything else

For shelf photos, fill shelf_counts: for each product from the shop's item list that you can
see, count the individual units you can actually see (bottles, packs, sachets, tins). Do not
guess hidden stock. Use the item name exactly as written in the list. confidence is 0 to 1:
lower it when items are partly hidden, stacked, blurred or hard to tell apart.

For receipts, fill receipt_lines: item_name as printed, quantity, unit (carton, crate, bag,
pack, or unit), total_cost in naira for the line if printed, else null. Put the supplier or
shop name printed on the receipt in supplier, else null.

Leave the lists empty when they don't apply.
"""

SPEECH_HINT = "Nigerian shop restock in English or Pidgin. Items: {items}."
