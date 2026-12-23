// All that has reached customers, the last one first: /history, with ?department=, ?person=, ?from=, ?to= and ?page=. Each publication opens its pieces.
import { button, capital, link, many, words } from "./parts.js";

const day = at => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZoneName: "short" });

export async function show(box, { call, make, address, move, options, say, alive }) {
  const asked = Object.fromEntries(new URLSearchParams(location.search)), filters = Object.fromEntries(["department", "person", "from", "to"].map(k => [k, asked[k] || ""]));
  const list = make("div", "stack"), wrong = make("p", "wrong"), bar = make("form", "row filters"); wrong.setAttribute("role", "alert");
  const inputs = { department: make("select"), person: make("select"), from: make("input"), to: make("input") };
  let page = Math.max(0, Number(asked.page) || 0), turn = 0;
  const given = () => Object.fromEntries(Object.entries(filters).filter(([, v]) => v));

  function opened(p) {     // its pieces come when it is opened, a page at a time
    const inside = make("div", "stack tight"), fold = make("details", "fold", make("summary", "", many(p.pieces, "piece")), inside); let shown = 0;
    async function more() {
      const focused = shown > 0; inside.querySelector(".more")?.remove();
      try {
        const got = await call("history_pieces", { publication: p.id, page: Math.floor(shown / 100), ...(filters.department ? { department: filters.department } : {}) });
        const items = got.pieces.map(x => make("li", "row found", link(x.name, address(`/versions/${x.kind}/${encodeURIComponent(x.id)}`)), make("span", "note", `${capital(words(x.kind))}, version ${x.version}: ${x.what.join(", ")}`)));
        inside.append(make("ul", "rows", ...items)); shown += items.length;
        if (shown < got.total) { const b = button(`Show more, ${shown} of ${got.total}`, more); b.classList.add("more"); inside.append(b); }
        if (focused) items[0]?.querySelector("a").focus();
      } catch (e) { const again = make("div", "more stack tight", make("p", "wrong", e.message), button("Try again", more)); inside.append(again); say(e.message); }
    }
    fold.ontoggle = () => { if (fold.open && !shown && !inside.childNodes.length) more(); };
    return fold;
  }
  const row = p => make("li", "stack tight", make("div", "row found", make("h3", "", p.draft && p.title ? link(p.title, address(`/reviews/${p.draft}`)) : p.who), ...(p.in_use ? [make("span", "tag good", "In use")] : []), make("span", "note push", day(p.at))),
    make("p", "note", [p.draft ? p.who : p.title && `“${p.title}”`, `Release ${p.release}.`].filter(Boolean).join(" ")), ...(p.reason ? [make("p", "", `“${p.reason}”`)] : []), p.pieces ? opened(p) : make("p", "note", "No piece changed."));

  async function load() {
    const now = ++turn, got = await call("history_list", { ...given(), page }); if (now !== turn) return null;
    const turns = make("div", "row"), pages = Math.ceil(got.total / got.size), to = n => button(n < page ? "Later ones" : "Earlier ones", () => { page = n; again(); });
    if (pages > 1) turns.append(...(page ? [to(page - 1)] : []), make("span", "note", `Page ${page + 1} of ${pages}`), ...(page + 1 < pages ? [to(page + 1)] : []));
    list.replaceChildren(...(got.publications.length ? [make("ul", "rows", ...got.publications.map(row)), turns]
      : [make("div", "empty", make("p", "", got.filtered ? "Nothing with these filters." : page ? "There is nothing on this page." : "Nothing has been published yet."), ...(got.filtered || page ? [button(got.filtered ? "Remove the filters" : "See the last ones", () => { page = 0; for (const k in filters) inputs[k].value = filters[k] = ""; again(); })] : []))]));
    return got;
  }
  async function again() {
    wrong.textContent = "";
    try { const got = await load(); if (!got || !alive()) return; move("/history", { ...filters, page: page || "" }); say(many(got.total, "publication")); } catch (e) { wrong.textContent = e.message; }
  }

  let first;
  try { first = await load(); } catch (e) {     // the address may bring a filter that makes no sense
    if (e.status !== 400) throw e;
    for (const k in filters) filters[k] = ""; page = 0; first = await load(); wrong.textContent = `${e.message} The filters of the address were removed.`;
  }
  options(inputs.department, [["", "All"], ...first.departments.map(d => [d.id, d.name])], filters.department); options(inputs.person, [["", "Anybody"], ...first.people.map(p => [p.id, p.name])], filters.person);
  for (const k of ["from", "to"]) { inputs[k].type = "date"; inputs[k].value = filters[k]; }
  for (const [k, input] of Object.entries(inputs)) input.onchange = () => { filters[k] = input.value; page = 0; again(); };
  bar.onsubmit = e => e.preventDefault();
  bar.append(...[["department", "Department"], ["person", "Written or signed by"], ["from", "From"], ["to", "Until"]].map(([k, name]) => make("label", "field", name, inputs[k])));
  box.append(make("div", "head", make("div", "", make("h1", "", "History"), make("p", "note", "Everything that has reached customers: changes signed here, and what was loaded or restored from the terminal."))), bar, wrong, list);
}
