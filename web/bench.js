// Where whoever tests talks as a customer, with what happens inside: /bench/<customer>. The customers are at the side.
// What a customer really gets is customer.js.
import { again, busy, forget, talk } from "./talk.js";
import { button, capital, data, fold, link, words } from "./parts.js";

export let fill = true;
let now = null;
export const shown = () => now?.shown();

export async function show(box, desk, id) {
  const { make, address, companyName, visit, api } = desk, { customers, examples, model } = await desk.info();
  const customer = id ?? Object.keys(customers)[0], c = customers[customer];
  fill = !!c;
  if (!id) desk.move(`/bench/${encodeURIComponent(customer)}`);

  const list = make("ul", "list", ...Object.entries(customers).map(([k, x]) => {
    const a = link(make("span", "", x.name), address(`/bench/${encodeURIComponent(k)}`)); a.append(make("span", "", x.market));
    if (k === customer) a.setAttribute("aria-current", "page");
    return make("li", "", a);
  }));
  const nav = make("nav", "stack", make("h2", "", "Talk as a customer"), list); nav.setAttribute("aria-label", "Customers");
  desk.side(c ? `Customer: ${c.name}, ${c.market}` : "Customers", [nav], !c);
  if (!c) { now = null; box.append(make("div", "head", make("h1", "", "Test bench")), make("div", "notice", make("p", "", list.childNodes.length ? "There is no such customer. Pick one from the list." : "This company has no customers. Bring them in with: python load.py"))); return; }

  const own = make("div", "stack");
  async function look() {     // what the chat can see changes with its actions
    try {
      const found = await api("customer", { customer });
      own.replaceChildren(...Object.entries(found).flatMap(([kind, all]) => Object.entries(all).map(([k, x]) => make("div", "stack boxed", make("h3", "", `${capital(words(kind))} ${k}`), data(x)))));
    } catch (e) { own.replaceChildren(make("p", "note", e.message)); }
  }
  const mine = talk(`chat/${customer}`, desk, { begin: () => ({ customer }), model, ideas: examples[customer] || [], inside: [fold("What the chat can see of this customer now", own)],
    hello: `You are ${c.name}, a customer from ${c.market}. Write in any language of the company, or pick an example.`, after: () => mine.look() });
  mine.look ??= look;
  mine.look(); now = mine;

  const wait = () => desk.say("Wait until the assistant has answered.");
  const fresh = button("New conversation", () => { if (mine.busy) return wait(); again(`chat/${customer}`, desk); visit(`/bench/${encodeURIComponent(customer)}`); });
  const test = button("Write a test with it", () => mine.id() ? visit("/tests/new", { conversation: mine.id() }) : desk.say("Write to the assistant first."));
  const page = link("See it as the customer", address(`/chat/${encodeURIComponent(customer)}`), "button");
  const ask = make("div", "notice", make("p", "", `This deletes every conversation, case and customer's report of ${companyName}, and puts its customers' data back as it was at the beginning.`)), error = make("p", "note");
  ask.hidden = true;
  const reset = button("Reset data", () => { ask.hidden = false; ask.querySelector("button").focus(); }, "plain");
  ask.append(make("div", "row",
    button("Delete and reset", async e => {
      if (busy(desk.company)) return wait();
      e.target.disabled = true;
      try { await api("reset"); forget(desk.company); await visit(`/bench/${encodeURIComponent(customer)}`); desk.say("The data is back to the beginning."); } catch (x) { error.textContent = x.message; e.target.disabled = false; }
    }, "danger"),
    button("Keep everything", () => { ask.hidden = true; reset.focus(); })), error);
  box.append(make("div", "head", make("div", "", make("h1", "", `Chat as ${c.name}`), make("p", "note", `Customer in ${c.market}. ${model.ready ? `${model.model} answers` : "Nobody answers yet"}`)), make("div", "row", reset, fresh, test, page), ask), mine.node);
}
