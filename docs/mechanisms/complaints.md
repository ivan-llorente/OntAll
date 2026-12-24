---
title: Complaints
summary: What makes a formal complaint different from any other message.
also: [claim, regulation, deadline, ombudsman, exact words, receipt]
code: [assistant/complaints.py, desk/complaints.py]
tests: [tests/test_complaints.py]
---
## In short

A complaint keeps the exact words of the customer, has a number and a deadline, and is reviewed by somebody who took no part. The deadline and the next step come from signed rules of each country. If nobody has signed them, no date is promised and no answer can be sent.

## The problem it solves

A complaint has legal effects. If a model sums it up, it may lose what matters. If it promises a deadline that it read in an article, it may be false.

## How it works

| What | How it is made sure |
|---|---|
| The words | They are kept letter by letter, and nobody can change them |
| The number | Code gives it, and the customer gets a receipt |
| The deadline | From the rules of the country, once they are signed |
| Who reviews it | Never whoever took part in the matter |
| The language | Somebody who speaks it reads the answer before it goes out |
| The end of the answer | Code adds where the customer can go and until when |
### Not every anger is a complaint
If the customer does not accept what they were told, the page offers them a complaint. It never sends one by itself.

## An example

A customer of Spain complains about a fee. The rules of that country say 15 working days for payments. The receipt has the date, already counted with the public holidays. The figures are of the invented bank.

## What it does not do

- It does not say who is right. A person does.
- It does not send anything to the authority. It tells the customer how to go there.

## Where you see it

- In the [chat](../screens/chat.md), where it is written and answered.
- In [Complaints](../screens/complaints.md), where it is reviewed.

## For whoever maintains it

- `complaint_rules` in `company.yaml` has, for each country, `signed`, `answer` and `next`.
- A complaint is a row of `complaint` with its case, so it uses the same screens to write and to act.
- When the data of a conversation are deleted, the complaint stays.
