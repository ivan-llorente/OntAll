// Before which day a piece has to be reviewed. What drafts, reviews and policies show of it. The pages in React have theirs in parts/dates.tsx.
// "Still correct" keeps the text and gives it another date: it publishes nothing.
import { make } from "./dom.js";
import { button, many, or } from "./parts.js";

export const day = iso => new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

// A policy goes on being checked by the code: what expires is the message that a customer hears
const HELD = "Its condition is still checked, but the chat no longer gives its message: it says that it cannot confirm it now, and passes the customer to a person.";

/** "Review before 23 June 2027", or what has passed. `p`: a place of a piece, as the server gives it */
export function says(p) {
  if (!p.review_by) return [make("span", "note", "Without a review date")];
  if (!p.passed) return [make("span", p.left < 30 ? "tag wait" : "", `Review before ${day(p.review_by)}`)];
  return [make("span", "tag bad", "Overdue"), make("span", "", `It had to be reviewed before ${day(p.review_by)}. ${p.stops ? p.kind === "policy" ? HELD : "The chat does not use it: it says that it cannot confirm it now, and passes the customer to a person." : "The chat goes on using it."}`)];
}

/** What many articles of a topic that expire on the same day will mean. `chosen`: [{topic, card, day}]. It warns, and stops nobody */
function crowded(chosen, topics, most) {
  const found = new Map();
  for (const x of chosen) if (x.topic && x.day) { const k = JSON.stringify([x.topic, x.day]); found.set(k, (found.get(k) ?? new Set()).add(x.card)); }
  return [...found].map(([k, cards]) => { const [topic, on] = JSON.parse(k), about = topics[topic]; return { name: about?.name ?? topic, on, n: cards.size + (about?.days[on] ?? 0) }; }).filter(x => x.n > most)
    .map(x => make("p", "notice", `${many(x.n, "article")} of “${x.name}” would have to be reviewed before the same day, ${day(x.on)}. If nobody does it in time, they all expire at once. Think of different days.`));
}

function when(value, first, label = "Review before") {
  const x = make("input"); x.type = "date"; x.value = value ?? "";
  const next = new Date(first); next.setUTCDate(next.getUTCDate() + 1); x.min = next.toISOString().slice(0, 10);
  return [make("label", "field narrow", label, x), x];
}

/** The form of "Still correct" for one or several places. `about`: {topics, most, first}. `done`: what to do with what the server answers */
export function correct(desk, places, about, done, cancel) {
  const { call, say, alive } = desk, proposed = places.map(p => p.proposed).sort()[0], [on, date] = when(proposed, about.first, "Review it again before"), what = make("textarea"), wrong = make("p", "wrong"), warns = make("div", "stack");
  what.rows = 2; what.maxLength = 500; wrong.setAttribute("role", "alert"); warns.setAttribute("aria-live", "polite");
  const warn = () => warns.replaceChildren(...crowded(places.map(p => ({ ...p, day: date.value })), about.topics, about.most)), go = make("button", "main", places.length > 1 ? `The ${places.length} are still correct` : "It is still correct");
  const form = make("form", "boxed stack still", make("p", "", "The text stays as it is. Nothing is published."), make("label", "field", "What you have checked it against", what, make("small", "", "A document, an address, a person. It stays in the history.")), on, warns, make("div", "row", go, button("Cancel", cancel, "plain")), wrong);
  date.onchange = warn; warn();
  form.onkeydown = e => { if (e.key === "Escape") cancel(); };
  form.onsubmit = async e => {
    e.preventDefault(); wrong.textContent = ""; go.disabled = true;
    try {
      const got = await call("expiry_keep", { pieces: places.map(({ kind, card, market, version }) => ({ kind, card, market, version })), review_by: date.value, checked_against: what.value });
      if (!alive()) return;
      await done(got); say(`Noted. The next review is before ${day(got.review_by)}.`);
    } catch (x) { if (!alive()) return; go.disabled = false; wrong.textContent = x.message; if (x.status === 409) wrong.append(" ", button("See how it is now", () => done(null).catch(y => { wrong.textContent = y.message; }))); else (x.field === "review_by" ? date : what).focus(); }
  };
  return { form, focus: () => what.focus() };
}

/** Why there is no button "Still correct" */
const cannot = p => p.who.length ? `${or(p.who)} can say that it is still correct.` : "Nobody else can say that it is still correct. Change it, or ask the access administrator for another person.";

/** The dates of a piece, with "Still correct" for whoever may say it. The page does not fail if this does. `short`: only the dates, in a draft */
export async function dates(desk, kind, card, { short = false, then } = {}) {
  const { call, alive } = desk, box = make("div", short ? "note" : "stack");
  async function load(focus) {
    let data;
    try { data = await call("expiry_get", { kind, card }); } catch (e) { box.replaceChildren(make("p", "notice", `Its review date could not be read. ${e.message}`), button("Try again", () => load(true))); return; }
    if (focus && !alive()) return;
    if (!data.places.length) { box.hidden = true; return; }
    if (short) return void box.replaceChildren(...data.places.filter(p => p.review_by || !p.market).map(p => make("p", "row", ...(p.name ? [`${p.name}:`] : []), ...says({ ...p, kind }))));
    box.replaceChildren(...data.places.map(p => {
      const at = make("div", "stack tight"), ask = button(p.review_by ? "Still correct" : "Give it a date", () => {
        const f = correct(desk, [{ ...p, kind, card, topic: data.topic }], data, async () => { await load(true); await then?.(); if (alive()) box.querySelector("button")?.focus({ preventScroll: true }); }, () => { at.replaceChildren(make("div", "row", ask)); ask.focus(); }); at.replaceChildren(f.form); f.focus();
      });
      if (p.can) at.append(make("div", "row", ask));
      return make("div", "stack tight", make("p", "row", ...(p.name || data.places.length > 1 ? [make("b", "", p.name ?? "The common text")] : []), ...says({ ...p, kind })),
        ...(p.checked_against ? [make("p", "note", `${p.by} said that it was correct. Checked against: ${p.checked_against}`)] : p.by ? [make("p", "note", `The date of ${p.by}, who signed it.`)] : []), at, ...(!p.can && p.passed ? [make("p", "note", cannot(p))] : []));
    }));
  }
  await load();
  return box;
}

/** In a review: before which day each piece has to be looked at again. `given` keeps what is chosen, {"kind/card": {place: day}}. Returns the nodes, and whether something is missing */
export function chooser(review, given, changed) {
  if (!review?.pieces.length) return { nodes: [], missing: () => false };
  const warns = make("div", "stack"), lines = [], at = p => `${p.kind}/${p.card}`; warns.setAttribute("aria-live", "polite");
  const warn = () => warns.replaceChildren(...crowded(review.pieces.flatMap(p => Object.values(given[at(p)] ?? {}).map(d => ({ topic: p.topic, card: p.card, day: d }))), review.topics, review.most));
  for (const p of review.pieces) for (const x of p.places) {
    const mine = given[at(p)] ??= {}; if (!(x.market in mine)) mine[x.market] = x.proposed ?? "";
    const [label, date] = when(mine[x.market], review.first, `“${p.title}”${x.name ? ` in ${x.name}` : ""}`);
    date.required = x.needed; date.onchange = () => { mine[x.market] = date.value; warn(); changed(); };
    label.append(make("small", "", [x.needed ? p.level === "high" ? "Compulsory: it is high risk." : "Compulsory: the date that it had has passed." : "Optional.", x.now ? `Now: before ${day(x.now)}.${x.needed ? "" : " If you leave it empty, that one stays."}` : "Now it has none."].join(" ")));
    lines.push(label);
  }
  warn();
  const some = review.pieces.some(p => p.places.some(x => x.needed));
  return { nodes: [make("fieldset", "boxed", make("legend", "", "Before which day does somebody have to look at it again?"), ...lines, warns,
    make("p", "note", review.stops ? "If that day comes and nobody has done it, the chat stops using what states a price, a deadline or a requirement. The rest goes on, and its owner sees it overdue." : "If that day comes and nobody has done it, its owner sees it overdue. The chat goes on using it."))],
  missing: () => some && review.pieces.some(p => p.places.some(x => x.needed && !given[at(p)]?.[x.market])) };
}

/** Only what somebody has chosen, as the server wants it */
export const chosen = given => Object.fromEntries(Object.entries(given).map(([k, x]) => [k, Object.fromEntries(Object.entries(x).filter(([, d]) => d))]).filter(([, x]) => Object.keys(x).length));
