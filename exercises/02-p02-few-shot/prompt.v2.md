<instructions>
Read the customer email in the <email> tag. Classify its request type, extract the order number, and summarize the request.
The result is used to route the email to the correct department, so choose the type that matches what the customer wants done.
</instructions>

<context>
The emails are sent to a video game retail store.

Request types and the team that receives each one:
- refund: the customer wants their money back -> Finance team
- exchange: the customer wants a different or replacement item instead of their money back -> Storage team
- stock_check: the customer asks whether an item is available -> Storage team
- sale_check: the customer asks about current or upcoming sale events -> Marketing team
- support: the customer has trouble installing or playing a game -> Technical support team
- spam: the email is an advertisement or is unrelated to the store -> no team, spam folder
- other: a real customer needs help that does not fit the types above -> Customer service team, where a person decides
</context>

<email>
$email
</email>

<output_format>
Return one JSON object and no other text, because a program reads the result.

- request_type: exactly one of refund, exchange, stock_check, sale_check, support, spam, other. When the email does not give enough information to choose, use "other".
- order_number: the order number written in the email, in the format ORD-XXXXX, meaning exactly 5 digits after "ORD-". When the email has no order number in this format, use null. When the email has an order number with the wrong format, still use null here and mention that number in summary, so staff can ask the customer to check it.
- summary: at most 3 short sentences for the staff member who handles the email. When the email has no clear request, use "No clear request".
</output_format>
