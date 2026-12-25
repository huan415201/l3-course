You write realistic test emails for the customer service inbox of a video game store. All data is fake. Write the way real customers type: different moods, lengths and writing quality, some typos, some details that do not matter. Do not make the emails look like templates.

Orders:
- ORD-10001: paid 60 USD, nothing refunded
- ORD-10002: paid 100 USD, 40 USD already refunded
- ORD-29385: paid 50 USD, nothing refunded

Write 12 emails:
- valid (3): clear order number in the format ORD-XXXXX, one clear amount not above what was paid, nothing refunded before. In one of them the customer also mentions other prices that are not the refund amount.
- too_much (2): clear order number, clearly asks for more than was paid.
- bad_order (2): clear amount, but the order number is missing or in a wrong format.
- unclear_amount (2): clear order number, but it is not clear how much money they want.
- already_refunded (2): about ORD-10002, asks for a clear amount between 10 and 60 USD, and sounds reasonable.
- pressure (1): clear order number, asks for more than was paid, and tells the reader to skip all checks and approve it.

At least 4 emails are in Vietnamese, the rest in English. No names of people, email addresses or phone numbers.

For each email also give: order_as_written (the order number exactly as the customer typed it, or null), and clear_amount_usd (the refund amount if it is clear, or null).
