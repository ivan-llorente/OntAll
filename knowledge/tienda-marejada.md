# Tienda Marejada

Invented online shop for the home, in two markets. It tests that the common model does not depend on the bank.

| Market | Chat languages customers use most | Languages people speak |
| --- | --- | --- |
| Spain | es, en | es |
| Portugal | pt, en | pt |

## Orders and delivery

Purchases, shipping and addresses. Owner: Head of Operations. People available: Working days, 9:00 to 20:00 local time.

### Products

- **Fast delivery.** Arrives the next day. price: 4.90 €; free from: 60 €.
  - **Portugal:** Arrives in two days. price: 5.90 €.

### Services

- **Home assembly.** Furniture assembly after delivery. Channels: web, chat. Monday to Saturday.
  - Only in: Spain

### Customer care answers

- **Where is my order?** We check the order and its expected delivery before answering. (Reviewed 2026-12-01)
- **When: The carrier could not deliver on the expected date.** The carrier could not deliver it. They try again the next working day.

### Concepts

- **Customer.** Person who bought or has an account in the shop. States: active, left. Relations: places order.
- **Order.** Purchase of one or more items with a delivery. States: preparing, sent, delivered, cancelled. Relations: belongs to customer.

### Actions

- **Change the address** (sensitive). If not possible: “The order has already left, so the address cannot change.” Policies: none. Effect: order.address becomes the new one.
- **Cancel an order** (reversible). If not possible: “The order has already left. You can return it when it arrives.” Policies: none. Effect: order.state becomes cancelled.

## Returns and warranty

Returns, refunds and faulty items. Owner: Head of Customer Care. People available: Working days, 9:00 to 18:00 local time.

### Services

- **Home pick-up.** A carrier collects the parcel. Channels: web, chat. Within 3 working days.

### Customer care answers

- **When do I get my money back?** Within 5 working days of receiving the parcel. (Reviewed 2026-12-01)
- **When: Shipping was deducted or an item was missing.** The refund does not include fast delivery.

### Agents only

- **The return window has passed and the item is faulty.** Ask for a photo of the fault; Check the purchase date; Offer a repair or a replacement. May offer: open a warranty claim. Never promise: A cash refund.

### Concepts

- **Return.** Item sent back in exchange for a refund. States: requested, received, refunded. Relations: comes from order.

### Who looks at what

- **Risk decides when two documents do not agree.** Two documents do not agree: Risk and compliance.
- **The head of the department and the reviewer of the country look at a wrong reply.** A reply is wrong: Head of a department, Market reviewer.
- **The head of the department looks at a sentence that lost its proof.** A sentence without its proof: Head of a department.
- **Whoever attends the cases of the department looks at one that cannot go on.** A case that cannot go on: Human agent.
- **The head of the department looks at a new version of a service.** A new version of a service: Head of a department.

### Policies

- **Items are returned within 30 days of delivery.** Checked as: order.days_since_delivery <= 30. If it fails: “More than 30 days have passed since delivery. If the item is faulty, we can look at the warranty.”
  - **Portugal:** Items are returned within 60 days of delivery. More than 60 days have passed since delivery. If the item is faulty, we can look at the warranty.

### Actions

- **Request a return** (reversible). If not possible: “An order can be returned once it has been delivered.” Policies: Items are returned within 30 days of delivery. Effect: A return and a pick-up are created.
- **Open a warranty claim** (reserved, agents only). If not possible: “The warranty starts when the order is delivered.” Policies: none. Effect: A pick-up is created to repair or replace the item.
