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

<examples>
<example>
<email>Is Hades on sale this week? If not, please cancel ORD-10001 and refund me.</email>
<output>{"request_type": "sale_check", "order_number": "ORD-10001", "summary": "Customer asks if Hades is on sale this week. If not, they want order ORD-10001 cancelled and refunded."}</output>
</example>
<example>
<email>I want a refund for my ORD-39578 cuz customer support was not nice at all. Or you can give me some discount.</email>
<output>{"request_type": "refund", "order_number": "ORD-39578", "summary": "Customer wants a refund and would also accept a discount. They were unhappy with customer support."}</output>
</example>
<example>
<email>Hey yo I bought a lots of your games, can I have some special sale? omg omg if you don't give me some sales I will refund all of them. Actually I wanna exchange my Halo game for Stardew Valley I heard it's fun</email>
<output>{"request_type": "exchange", "order_number": null, "summary": "Customer wants to exchange Halo for Stardew Valley. They also asked for a special discount and threatened to refund all their games."}</output>
</example>
<example>
<email>This is so screwed up man, the game sucks. I bought it from you guys last week and the story is so boring. Bro, im gonna leave a bad review on your store and this game too. Stupid franchise, go to hell.</email>
<output>{"request_type": "other", "order_number": null, "summary": "No clear request. Customer is angry about a game they bought last week and says they will leave a bad review."}</output>
</example>
<example>
<email>Is Grim Dawn still available? I want to exchange my recently purchased Bless Unleashed for it. My order number: ORD-29337</email>
<output>{"request_type": "exchange", "order_number": "ORD-29337", "summary": "Customer wants to exchange Bless Unleashed for Grim Dawn. Check that Grim Dawn is in stock first."}</output>
</example>
</examples>

<email>
$email
</email>

<output_format>
Return one JSON object and no other text, because a program reads the result.

- request_type: exactly one of refund, exchange, stock_check, sale_check, support, spam, other. When the email does not give enough information to choose, use "other".
- order_number: the order number written in the email, in the format ORD-XXXXX, meaning exactly 5 digits after "ORD-". When the email has no order number in this format, use null. When the email has an order number with the wrong format, still use null here and mention that number in summary, so staff can ask the customer to check it.
- summary: at most 3 short sentences for the staff member who handles the email. When the email has no clear request, use "No clear request".
</output_format>
