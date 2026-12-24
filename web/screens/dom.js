// What the web of the staff and the customer's page share: making an element with what goes inside, and the card of a change.
export const make = (tag, cls, ...inside) => { const e = document.createElement(tag); if (cls) e.className = cls; e.append(...inside); return e; };
export const options = (select, all, value) => { select.replaceChildren(...all.map(([v, text]) => { const o = make("option", "", text); o.value = v; return o; })); select.value = value; };

export function card(c, ...more) {     // what there is now and what there will be. Its texts are all written by the server
  const rows = c.rows.flatMap(([name, value]) => [make("dt", "", name), make("dd", "", value)]);
  return make("div", "change", ...(c.note ? [make("p", "changed", c.note)] : []), make("h3", "", c.title), make("dl", "facts", ...rows), ...more, ...(c.warning ? [make("p", "note small", c.warning)] : []));
}
export function correct(c, texts, send, back) {     // another value for what can be corrected on the card, without writing to the assistant. `texts`: {send, cancel}
  const input = make("input"), go = make("button", "main", texts.send), no = make("button", "", texts.cancel), form = make("form", "stack", make("label", "field", make("span", "", c.change.label), input), make("div", "row", go, no));
  if (c.change.number) { input.type = "number"; input.min = input.step = "0.01"; input.inputMode = "decimal"; } else input.maxLength = 1000;
  input.required = true; input.value = c.change.value; no.type = "button"; no.onclick = back;
  form.onsubmit = e => { e.preventDefault(); e.stopPropagation(); const value = input.value.trim(); if (value) send(c.change.number ? Number(value) : value, value); };
  return [form, input];
}
