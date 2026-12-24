// The content as customers get it: the search and the departments at the side; a topic, an article, another piece or what a search found in the page.
// Addresses: /content, /content/<kind>/<id>, and ?words=, ?market=, ?department=, ?kind= and ?undated= after them.
import { facts as fields, origin } from "./parts.js";
import { dates, undated } from "./review-dates.js";
import { stopped, stopper } from "./stopping.js";
import { improvements, suggested } from "./suggested.js";

const HOME = "/content", STOPS = ["article", "topic", "product", "reason", "action"];
const first = {};     // the release that this page saw first, by company. Reloading forgets it

export async function show(box, desk, kind, id) {
  const { call, make, address, visit, options, say, alive, side: atSide } = desk;
  const asked = Object.fromEntries(new URLSearchParams(location.search)), { company } = asked;
  const at = kind && id ? { kind, id } : null, others = !["topic", "article"].includes(kind);
  const newer = make("div");
  let market = asked.market || "", turn = 0;

  async function get(name, body = {}) {
    const data = await call(`content_${name}`, body);
    first[company] ??= data.release;
    if (first[company] !== data.release && !newer.childNodes.length) {
      const text = "There is a newer version. Reload.", again = make("button", "", "Reload");
      again.onclick = () => location.reload();
      newer.append(make("div", "notice", make("p", "", text), again)); say(text);
    }
    return data;
  }

  // ---- Small parts
  const link = (kind, id, text) => { const a = make("a", "", text); a.href = address(`${HOME}/${encodeURIComponent(kind)}/${encodeURIComponent(id)}`, { market, kind: asked.kind }); return a; };
  const links = all => make("ul", "links", ...all.map(x => make("li", "", ...(x.before ? [x.before] : []), link(x.kind, x.id, x.name))));
  const lines = all => all.length > 1 ? make("ul", "", ...all.map(x => make("li", "", x))) : make("p", "", all[0] ?? "None");
  const button = (text, work) => { const b = make("button", "", text); b.type = "button"; b.onclick = work; return b; };
  const marked = parts => parts.map((x, n) => n % 2 ? make("mark", "", x) : x);     // the server says which words it found
  const and = names => new Intl.ListFormat("en-GB").format(names);
  const day = text => new Date(text).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  const INTERNAL = "Internal: customers never see it";
  function countries({ exists, own }, names) {
    const all = Object.keys(names), out = all.filter(m => !exists.includes(m)), of = list => and(list.map(m => names[m]));
    const where = !out.length ? "All" : !exists.length ? "None" : out.length < exists.length ? `All but ${of(out)}` : `Only ${of(exists)}`;
    const theirs = own.length ? `${own.length} ${own.length === 1 ? "has its" : "have their"} own answer` : "";
    return where === "All" && theirs ? theirs : [where, theirs].filter(Boolean).join(". ");
  }
  function failed(e, again) {     // in the place of what did not come, so that the rest of the page stays
    say(e.message);
    return make("div", "stack", make("p", "notice", e.message), ...([400, 403].includes(e.status) ? [] : [button("Try again", again)]));
  }

  // The heading of a piece: where it is, its name and what it is
  function heading(crumbs, title, ...rest) {
    const trail = make("nav", "crumbs", ...crumbs); trail.setAttribute("aria-label", "Where you are");
    return make("div", "", trail, make("div", "head", make("div", "", make("h1", "", title), ...rest)));
  }
  const go = (text, path, more, cls = "button") => { const a = make("a", cls, text); a.href = address(path, more); return a; };
  function change(kind, id) {     // opens the draft that this person has with the piece, or a new one
    const said = make("p", "wrong"), b = button("Change", async () => {
      b.disabled = true;
      try { visit(`/drafts/${(await call("draft_open", { kind, card: id })).id}`, { kind, card: id }); } catch (e) { b.disabled = false; said.textContent = e.message; say(e.message); }
    });
    b.className = "main";
    return make("div", "", b, said);
  }
  const versions = () => go("Versions", `/versions/${kind}/${encodeURIComponent(id)}`);
  const columns = (parts, about) => make("div", "columns", make("div", "stack wide", ...parts), make("aside", "boxed", fields(about)));

  /** Before which day it has to be reviewed. After "Still correct" the whole page is read again, because it may have been stopped */
  const reviewed = async () => { const inside = await dates(desk, kind, id, { then: () => visit(location.pathname, asked) }); return inside.hidden ? [] : [make("section", "panel", make("h2", "", "Next review"), inside)]; };

  const columnsWith = (aside, ...parts) => make("div", "columns", make("div", "stack wide", ...parts), aside);

  const withButtons = (box, ...buttons) => { if (buttons.length) box.querySelector(".head").append(make("div", "row", ...buttons)); return box; };

  // ---- What the assistant sees: the only part that depends on the country chosen, so it changes by itself
  function panels(data, again) {
    const ties = make("section", "panel"), sees = make("section", "panel"), select = make("select"), change = make("div", "stack wide", sees, ties);
    options(select, Object.entries(data.markets), data.sees.market);
    const pick = make("label", "row", "Read it as in ", select);
    function paint({ sees: s, opens_with: with_ }) {
      const where = data.markets[s.market], names = { product: "Products", reason: "Reasons", policy: "Policies", action: "Actions" };
      ties.replaceChildren(make("h2", "", "What else opens with it"), make("p", "note", `When the assistant opens this topic in ${where}, these pieces come too.`),
        Object.keys(with_).length ? fields(Object.entries(with_).map(([k, all]) => [names[k], links(all)])) : make("p", "", "Nothing else."));
      const inside = [make("header", "", make("h2", "", "What the assistant sees"), pick)];
      if (!s.exists) inside.push(make("p", "", `Nothing: this topic does not exist in ${where}.`));
      else {
        inside.push(make("h3", "", "Before it opens the topic"));
        inside.push(s.listed ? make("pre", "", s.line) : make("p", "", `The company has more than ${s.limit} topics, so they are not listed for it. It finds this one by the words of its name, its description and its questions.`));
        const long = make("pre", "long", s.opens); long.tabIndex = 0; long.setAttribute("aria-label", "What the assistant gets");
        inside.push(make("details", "fold", make("summary", "", `What it gets when it opens it in ${where}`), long));
      }
      sees.replaceChildren(...inside);
    }
    paint(data);
    select.onchange = async () => {
      const now = ++turn, chosen = select.value;
      say("Loading…");
      try {
        const next = await again(chosen);
        if (now !== turn) return;
        market = chosen; history.replaceState(null, "", address(location.pathname, { ...asked, market }));
        paint(next); select.focus(); say(`Now as in ${data.markets[chosen]}.`);
      } catch (e) { if (now === turn) { select.value = data.sees.market; sees.append(failed(e, () => { select.value = chosen; select.onchange(); })); } }
    };
    return change;
  }

  // ---- The pages of the centre
  /** What was changed in this piece from the console, or nothing. If it cannot be read, the page opens the same */
  async function past() {
    const { changes } = await call("review_history", { kind, card: id }).catch(() => ({ changes: [] }));
    return changes.length ? [make("section", "panel", make("h2", "", "Published changes"), make("ul", "rows", ...changes.map(c => {
      const a = make("a", "", c.title); a.href = address(`/reviews/${c.id}`);
      return make("li", "row found", a, ...(c.look ? [make("span", "tag wait", "You have not looked at it")] : []), make("span", "note", `${c.reason} Written by ${c.asked_by}, signed by ${and(c.signed)}.`), make("span", "note push", new Date(c.at).toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZoneName: "short" })));
    })))] : [];
  }

  async function topicPage() {
    const data = await get("topic", { topic: id, market: market || undefined }), t = data.topic;
    const body = make("tbody"), more = make("div", "turn");
    let shown = 0;
    const improve = improvements({ call, make, address, visit, say, alive }, id);
    function add(page) {
      shown += page.articles.length;
      const cell = (name, ...inside) => { const td = make("td", "", ...inside); td.dataset.of = name; return td; };
      body.append(...page.articles.map(a => {
        const head = make("th", "title", link("article", a.id, a.questions[0]), ...(a.questions.length > 1 ? [make("span", "note", ` +${a.questions.length - 1}`)] : [])); head.scope = "row";
        return make("tr", "", head, cell("Answer", make("span", "two", a.answer ?? "Each country has its own answer.")), cell("Countries", countries(a, data.markets)), improve.cell(a.id));
      }));
      more.replaceChildren(...(page.total > page.size ? [make("span", "note", `Showing ${shown} of ${page.total}`)] : []), ...(shown < page.total ? [button("Show more", next)] : []));
    }
    async function next() {
      more.replaceChildren(make("span", "note", "Loading…"));
      try {
        const page = await get("topic", { topic: id, market: market || undefined, page: Math.floor(shown / data.size) }), from = body.children.length;
        add(page); body.children[from]?.querySelector("a").focus(); say(`Showing ${shown} of ${page.total}`);
      } catch (e) { more.replaceChildren(failed(e, next)); }
    }
    add(data);
    const heads = make("tr", "", ...["Question it answers", "Answer", "Countries", "Can be improved"].map(x => { const th = make("th", "", x); th.scope = "col"; return th; }));
    const table = make("div", "table questions", make("table", "", make("thead", "", heads), body));
    return [withButtons(heading([t.department], t.name, make("p", "note", "Topic")), go("See how it is found", `/finding/${encodeURIComponent(id)}`), ...(t.made ? [] : [versions()]), ...(t.write ? [go("Write a new article here", "/drafts/new", { kind: "article", topic: id })] : []), ...(t.change ? [change("topic", id)] : [])), columns([
      make("section", "panel", make("h2", "", "Description"), make("p", "quote", t.covers), make("p", "note", "It is what the assistant reads to decide which topic to open.")),
      make("section", "panel", make("h2", "", "Articles"), data.total ? table : make("p", "", "This topic has no articles."), more),
      ...await reviewed(), panels(data, m => get("topic", { topic: id, market: m })), ...await past()],
    [["Department", t.department], ["Articles", String(data.total)], ["Concepts", links(t.concepts)], ...(t.made ? [["Origin", make("span", "tag other", "Made from the concept")]] : [])])];
  }

  async function articlePage() {
    const data = await get("article", { article: id, market: market || undefined }), a = data.article;
    const applies = a.common_in.length === data.by_country.length ? [] : [make("p", "note", a.common_in.length ? `This answer applies in ${and(a.common_in)}. See the other countries below.` : "No country uses this common answer. Each one has its own, below.")];
    const country = c => {
      const tag = { same: ["Same answer", "tag good"], own: ["Its own answer", "tag other"], none: ["Does not exist here", "tag"] }[c.state];
      return [c.name, make("span", tag[1], tag[0]), ...(c.answer ? [make("p", "", c.answer)] : []), ...(c.questions ? [make("p", "note", "Its own questions:"), lines(c.questions)] : []), ...(c.sources ? [make("div", "note", "Source: ", origin(c.sources))] : [])];
    };
    return [
      withButtons(heading([a.department, link("topic", a.topic.id, a.topic.name)], a.questions[0], make("p", "note", "Article")), versions(), ...(a.change ? [change("article", id)] : [])), columns([
        make("section", "panel", make("h2", "", applies.length ? "Common answer" : "Answer"), ...applies, ...(a.answer ? [make("p", "quote", a.answer)] : [])),
        ...(a.questions.length > 1 ? [make("section", "panel", make("h2", "", "Other ways to ask it"), lines(a.questions.slice(1)))] : []),
        make("section", "panel", make("h2", "", "By country"), fields(data.by_country.map(country))),
        ...await reviewed(), panels(data, m => get("article", { article: id, market: m })), ...await past()],
      [["Topic", link("topic", a.topic.id, a.topic.name), ...(a.topic.made ? [make("p", "", make("span", "tag other", "Made from the concept"))] : [])], ["Concepts", links(a.concepts)], ["Last review", day(a.reviewed)], ["Source", origin(a.sources)], ["Id", a.id]])];
  }

  async function piecePage() {
    const { card: c, by_country } = await get("card", { kind, id });
    const parts = all => all.map(f => [f.name, ...(f.internal ? [make("span", "tag other", INTERNAL)] : []), f.links ? f.links.length ? links(f.links) : "None" : lines(f.lines)]);
    const country = x => x.state === "own" ? [x.name, make("span", "tag other", "Changes here"), fields(parts(x.fields)), ...(x.sources?.length ? [make("div", "note", "Source: ", origin(x.sources))] : [])]
      : [x.name, make("span", x.state === "same" ? "tag good" : "tag", x.state === "same" ? "The same" : "Does not exist here")];
    return [
      withButtons(heading([c.department], c.title, make("p", "note", `${kind[0].toUpperCase()}${kind.slice(1)}`), ...(c.internal ? [make("p", "", make("span", "tag other", INTERNAL))] : [])), versions(), ...(c.change ? [change(kind, id)] : []), ...(["policy", "action"].includes(kind) ? [go("Open its editor", `/policies/${kind === "action" ? "actions/" : ""}${encodeURIComponent(id)}`)] : [])), columns([
        make("section", "panel", make("h2", "", "What it says"), fields(parts(c.fields))),
        make("section", "panel", make("h2", "", "By country"), fields(by_country.map(country))), ...await reviewed(), ...await past()],
      [["Department", c.department], ["Source", origin(c.sources)], ["Id", c.id]])];
  }

  async function searchPage() {
    const data = await get("search", { words: asked.words, market: market || undefined, department: asked.department || undefined });
    const group = (kind, name, { total, items }) => make("section", "panel", make("h2", "", `${name} (${total})`),
      make("ul", "rows found", ...items.map(x => make("li", "", link(kind, x.id, ""), ...(x.text ? [make("p", "two", ...marked(x.text))] : []),
        ...Object.entries(x.own).map(([m, text]) => make("p", "note", `In ${data.markets[m]}: `, ...marked(text)))))),
      ...(total > items.length ? [make("p", "note", `Showing ${items.length} of ${total}. Add a word to find fewer.`)] : []));
    const found = [["topic", "Topics", data.topics], ["article", "Articles", data.articles], ...data.others.map(o => [o.kind, o.name, o])].filter(([, , g]) => g.total);
    const result = found.map(([kind, name, g]) => {
      const part = group(kind, name, g);
      part.querySelectorAll("li > a").forEach((a, n) => a.append(make("span", "", ...marked(g.items[n].name))));
      return part;
    });
    const head = make("div", "head", make("h1", "", `Results for “${data.words}”`));
    return result.length ? [head, ...result] : [head, make("p", "notice", "Nothing with those words. Try a customer's word or another topic.")];
  }

  const plural = (n, word) => `${n.toLocaleString("en-GB")} ${word}${n === 1 ? "" : "s"}`;
  async function home() {
    const [tree, now] = await Promise.all([treeCome, call("stop_list").catch(() => ({ stops: [] }))]), figure = (n, name) => make("div", "", make("dt", "", name), make("dd", "", n.toLocaleString("en-GB")));
    return [columnsWith(suggested({ call, make, address, visit, say, alive }), make("div", "head", make("div", "", make("h1", "", "Content"), make("p", "note", `${plural(tree.articles, "article")} in ${plural(tree.topics, "topic")}. Open any of them to change it.`)),
      make("div", "row", go("See how it is found", "/finding"), go("Drafts", "/drafts"), go("Without a review date", HOME, { undated: 1 }), ...(tree.write ? [go("Write a new one", "/drafts/new", {}, "button main")] : []))),
      ...(now.stops.length ? [make("section", "stack", make("h2", "only-read", "Stopped now"), ...now.stops.map(s => stopped(desk, s, true)))] : []),
      make("dl", "metrics", figure(tree.articles, "articles"), figure(tree.topics, "topics"), figure(tree.departments.length, "departments"), figure(Object.keys(tree.markets).length, "countries")),
      make("section", "panel", make("h2", "", "Other pieces"), make("p", "note", "What the articles and the actions rest on."),
        make("ul", "links", ...tree.kinds.filter(k => k.total).map(k => { const a = make("a", "", `${k.name} (${k.total})`); a.href = address(HOME, { kind: k.id, market }); return make("li", "", a); }))))];
  }
  async function centre() {
    if (kind && id && STOPS.includes(kind)) {
      const [page, stop] = await Promise.all([kind === "topic" ? topicPage() : kind === "article" ? articlePage() : piecePage(), stopper(desk, kind, id)]);
      const buttons = page[0].querySelector(".head"); if (stop.button) (buttons.querySelector(":scope > .row") ?? buttons.appendChild(make("div", "row"))).append(stop.button);
      return [page[0], stop.node, ...page.slice(1)];
    }
    if (kind) return !id ? [make("p", "notice", "The address does not say which piece. Pick one from the list.")] : kind === "topic" ? topicPage() : kind === "article" ? articlePage() : piecePage();
    return asked.undated ? undated(desk) : asked.words ? searchPage() : home();
  }

  // ---- The left column
  function branch(d, tree) {
    const list = make("div"), box = make("details", "fold branch", make("summary", "", make("span", "", d.name), make("span", "count", tree.kind === "topic" ? `${d.articles} article${d.articles === 1 ? "" : "s"}` : String(d.total))), list);
    function paint(page) {
      const items = page.items.map(x => {
        const a = link(tree.kind, x.id, ""); a.append(make("span", "", x.name), ...("articles" in x ? [make("span", "", String(x.articles))] : []));
        if ("articles" in x) a.lastChild.append(make("span", "only-read", " articles"));
        if (tree.current === x.id) a.setAttribute("aria-current", kind === "article" ? "true" : "page");
        return make("li", "", a);
      });
      const from = page.page * page.size, turns = make("div", "turn");
      if (d.total > page.size) turns.append(make("span", "note", `${from + 1} to ${from + items.length} of ${d.total}`), ...(page.page ? [button("Previous", () => load(page.page - 1))] : []), ...(from + items.length < d.total ? [button("Next", () => load(page.page + 1))] : []));
      list.replaceChildren(items.length ? make("ul", "list", ...items) : make("p", "note", "None in this department."), turns);
    }
    async function load(page) {
      list.replaceChildren(make("p", "note", "Loading…"));
      try { paint(await get("tree", { kind: tree.kind, department: d.id, page })); say(`${d.name} loaded.`); } catch (e) { list.replaceChildren(failed(e, () => load(page))); }
    }
    if (d.open) { paint(d.open); box.open = true; }
    box.ontoggle = () => { if (box.open && !list.childNodes.length) load(0); };
    return box;
  }

  function left(tree) {
    const words = make("input"), where = make("select"), team = make("select"), what = make("select"), go = make("button", "main", "Search");
    words.type = "search"; words.maxLength = 200; words.value = asked.words || ""; words.required = true;
    options(where, [["", "Any country"], ...Object.entries(tree.markets)], market in tree.markets ? market : "");
    options(team, [["", "Any department"], ...tree.departments.map(d => [d.id, d.name])], tree.departments.some(d => d.id === asked.department) ? asked.department : "");
    options(what, [["topic", "Topics and articles"], ...tree.kinds.map(k => [k.id, `${k.name} (${k.total})`])], tree.kind);
    const more = make("details", "fold", make("summary", "", "Limit the search"), make("div", "stack", make("label", "field", "Country", where), make("label", "field", "Department", team)));
    more.open = !!(where.value || team.value);
    const form = make("form", "stack", make("label", "field", "Search the content", words), more, go);
    form.role = "search";
    form.onsubmit = e => { e.preventDefault(); if (words.value.trim()) visit(HOME, { words: words.value.trim(), market: where.value, department: team.value, kind: asked.kind }); };
    what.onchange = () => visit(HOME, { kind: what.value === "topic" ? "" : what.value, market });
    return make("div", "stack wide", form, make("div", "stack", make("label", "field", "Show", what), ...(tree.made ? [make("p", "note", "Nobody has written topics for this company. These are made from its concepts.")] : []),
      make("nav", "", ...tree.departments.map(d => branch(d, tree)))));
  }

  // The list of the kind that is open, and if none is, of the one chosen
  const wanted = at && others ? kind : asked.kind, middle = make("div", "stack wide");
  const list = () => get("tree", { ...(wanted ? { kind: wanted } : {}), ...(at ? { at } : {}) });
  const treeCome = list().catch(e => { if (e.status !== 400) throw e; return get("tree"); });      // a kind that does not exist: the address is wrong, and the centre says it
  async function fill() {
    try { middle.replaceChildren(...await centre()); } catch (e) { if (e.status === 403) throw e; middle.replaceChildren(failed(e, fill)); }
  }
  const [tree] = await Promise.all([treeCome, fill()]);
  tree.current = tree.at ?? id;
  const side = left(tree);
  side.querySelector("nav").setAttribute("aria-label", "Departments");
  atSide("Search or choose from the list", [side], !(at || asked.words));
  box.append(newer, middle);
}
