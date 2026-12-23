// The content, to read it: the departments on the left; a topic, an article, another piece or what a search found in the centre.
// Addresses: /console/content, /console/content/<kind>/<id>, and ?words=, ?market=, ?department= and ?kind= after them.
const HOME = "/console/content";
const first = {};     // the release that this page saw first, by company. Reloading forgets it

export async function show(box, { call, make, address, visit, options, say }, kind, id) {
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
      newer.append(make("div", "notice newer", text, again)); say(text);
    }
    return data;
  }

  // ---- Small parts
  const link = (kind, id, text) => { const a = make("a", "", text); a.href = address(`${HOME}/${encodeURIComponent(kind)}/${encodeURIComponent(id)}`, { market, kind: asked.kind }); return a; };
  const links = all => make("ul", "plain links", ...all.map(x => make("li", "", ...(x.before ? [x.before] : []), link(x.kind, x.id, x.name))));
  const lines = all => all.length > 1 ? make("ul", "", ...all.map(x => make("li", "", x))) : make("p", "", all[0] ?? "None");
  const button = (text, work) => { const b = make("button", "", text); b.type = "button"; b.onclick = work; return b; };
  const marked = parts => parts.map((x, n) => n % 2 ? make("mark", "", x) : x);     // the server says which words it found
  const and = names => new Intl.ListFormat("en-GB").format(names);
  const day = text => new Date(text).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  const fields = rows => { const dl = make("dl", "fields"); for (const [name, ...value] of rows) dl.append(make("dt", "", name), make("dd", "", ...value)); return dl; };
  const INTERNAL = "Internal: customers never see it";
  function origin(source) {
    if (!source) return "No source noted";
    if (!/^https?:\/\//.test(source)) return source;
    const a = make("a", "", source); a.href = source; a.target = "_blank"; a.rel = "noopener noreferrer"; a.className = "out"; return a;
  }
  function countries({ exists, own }, names) {
    const all = Object.keys(names), out = all.filter(m => !exists.includes(m)), of = list => and(list.map(m => names[m]));
    const where = !out.length ? "All" : !exists.length ? "None" : out.length < exists.length ? `All but ${of(out)}` : `Only ${of(exists)}`;
    const theirs = own.length ? `${own.length} ${own.length === 1 ? "has its" : "have their"} own answer` : "";
    return where === "All" && theirs ? theirs : [where, theirs].filter(Boolean).join(". ");
  }
  function failed(e, again) {     // in the place of what did not come, so that the rest of the page stays
    say(e.message);
    return make("div", "piece", make("p", "notice", e.message), ...([400, 403].includes(e.status) ? [] : [button("Try again", again)]));
  }

  // ---- What the assistant sees: the only part that depends on the country chosen, so it changes by itself
  function panels(data, again) {
    const ties = make("section", "card"), sees = make("section", "card"), select = make("select"), change = make("div", "piece", ties, sees);
    options(select, Object.entries(data.markets), data.sees.market);
    const pick = make("label", "pick", "Country", select);
    function paint({ sees: s, opens_with: with_ }) {
      const where = data.markets[s.market], names = { product: "Products", reason: "Reasons", policy: "Policies", action: "Actions" };
      ties.replaceChildren(make("h2", "", "What else opens with it"), make("p", "note", `When the assistant opens this topic in ${where}, these pieces come too.`),
        Object.keys(with_).length ? fields(Object.entries(with_).map(([k, all]) => [names[k], links(all)])) : make("p", "", "Nothing else."));
      const inside = [make("h2", "", "What the assistant sees"), pick];
      if (!s.exists) inside.push(make("p", "", `Nothing: this topic does not exist in ${where}.`));
      else {
        inside.push(make("h3", "", "Before it opens the topic"));
        inside.push(s.listed ? make("pre", "", s.line) : make("p", "", `The company has more than ${s.limit} topics, so they are not listed for it. It finds this one by the words of its name, its description and its questions.`));
        const long = make("pre", "long", s.opens); long.tabIndex = 0; long.setAttribute("aria-label", "What the assistant gets");
        inside.push(make("details", "", make("summary", "", `What it gets when it opens it in ${where}`), long));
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
  async function topicPage() {
    const data = await get("topic", { topic: id, market: market || undefined }), t = data.topic;
    const body = make("tbody"), more = make("div", "turn");
    let shown = 0;
    function add(page) {
      shown += page.articles.length;
      const cell = (name, ...inside) => { const td = make("td", "", ...inside); td.dataset.of = name; return td; };
      body.append(...page.articles.map(a => {
        const head = make("th", "", link("article", a.id, a.questions[0]), ...(a.questions.length > 1 ? [make("span", "note", ` +${a.questions.length - 1}`)] : [])); head.scope = "row";
        return make("tr", "", head, cell("Answer", make("span", "two", a.answer ?? "Each country has its own answer.")), cell("Countries", countries(a, data.markets)), cell("Can be improved", make("span", "note", "Not checked yet")));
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
    const about = make("section", "card", make("p", "trail", t.department), make("h2", "", t.name), ...(t.made ? [make("p", "", make("span", "tag", "Made from the concept"))] : []),
      make("p", "", `Description: «${t.covers}»`), make("p", "note", "It is what the assistant reads to decide which topic to open."), fields([["Concepts", links(t.concepts)]]));
    return [about, make("section", "card", make("h2", "", "Articles"), data.total ? make("table", "rows", make("thead", "", heads), body) : make("p", "", "This topic has no articles."), more),
      panels(data, m => get("topic", { topic: id, market: m }))];
  }

  async function articlePage() {
    const data = await get("article", { article: id, market: market || undefined }), a = data.article;
    const applies = a.common_in.length === data.by_country.length ? [] : [make("p", "note", a.common_in.length ? `This answer applies in ${and(a.common_in)}. See the other countries below.` : "No country uses this common answer. Each one has its own, below.")];
    const country = c => {
      const tag = { same: ["Same answer", "tag good"], own: ["Its own answer", "tag"], none: ["Does not exist here", "tag none"] }[c.state];
      return [c.name, make("span", tag[1], tag[0]), ...(c.answer ? [make("p", "", c.answer)] : []), ...(c.questions ? [make("p", "note", "Its own questions:"), lines(c.questions)] : []), ...(c.source ? [make("p", "note", "Source: ", origin(c.source))] : [])];
    };
    return [
      make("section", "card", make("p", "trail", a.department, " › ", link("topic", a.topic.id, a.topic.name)), make("h2", "", a.questions[0]), ...applies,
        fields([["Questions", lines(a.questions)], [applies.length ? "Common answer" : "Answer", make("p", "", a.answer)], ["Topic", links([{ kind: "topic", ...a.topic }]), ...(a.topic.made ? [make("span", "tag", "Made from the concept")] : [])],
          ["Concepts", links(a.concepts)], ["Last review", day(a.reviewed)], ["Source", origin(a.source)], ["Id", a.id]])),
      make("section", "card", make("h2", "", "By country"), fields(data.by_country.map(country))),
      panels(data, m => get("article", { article: id, market: m }))];
  }

  async function piecePage() {
    const { card: c, by_country } = await get("card", { kind, id });
    const parts = all => all.map(f => [f.name, ...(f.internal ? [make("span", "tag", INTERNAL)] : []), f.links ? f.links.length ? links(f.links) : "None" : lines(f.lines)]);
    const country = x => x.state === "own" ? [x.name, make("span", "tag", "Changes here"), fields(parts(x.fields)), ...(x.source ? [make("p", "note", "Source: ", origin(x.source))] : [])]
      : [x.name, make("span", x.state === "same" ? "tag good" : "tag none", x.state === "same" ? "The same" : "Does not exist here")];
    return [
      make("section", "card", make("p", "trail", `${c.department} › ${kind[0].toUpperCase()}${kind.slice(1)}`), make("h2", "", c.title), ...(c.internal ? [make("p", "", make("span", "tag", INTERNAL))] : []),
        fields([...parts(c.fields), ["Source", origin(c.source)], ["Id", c.id]])),
      make("section", "card", make("h2", "", "By country"), fields(by_country.map(country)))];
  }

  async function searchPage() {
    const data = await get("search", { words: asked.words, market: market || undefined, department: asked.department || undefined });
    const group = (kind, name, { total, items }) => make("section", "card", make("h2", "", `${name} (${total})`),
      make("ul", "plain rows", ...items.map(x => make("li", "", link(kind, x.id, ""), ...(x.text ? [make("p", "two", ...marked(x.text))] : []),
        ...Object.entries(x.own).map(([m, text]) => make("p", "note", `In ${data.markets[m]}: `, ...marked(text)))))),
      ...(total > items.length ? [make("p", "note", `Showing ${items.length} of ${total}. Add a word to find fewer.`)] : []));
    const found = [["topic", "Topics", data.topics], ["article", "Articles", data.articles], ...data.others.map(o => [o.kind, o.name, o])].filter(([, , g]) => g.total);
    const result = found.map(([kind, name, g]) => {
      const part = group(kind, name, g);
      part.querySelectorAll("li > a").forEach((a, n) => a.append(make("span", "", ...marked(g.items[n].name))));
      return part;
    });
    const head = make("h2", "", `Results for «${data.words}»`);
    return result.length ? [head, ...result] : [head, make("p", "notice", "Nothing with those words. Try a customer's word or another topic.")];
  }

  async function centre() {
    if (kind) return !id ? [make("p", "notice", "The address does not say which piece. Pick one from the list.")] : kind === "topic" ? topicPage() : kind === "article" ? articlePage() : piecePage();
    return asked.words ? searchPage() : [make("section", "card", make("h2", "", "Choose what to read"), make("p", "", "Pick a topic from the list, or search for a customer's word."))];
  }

  // ---- The left column
  function branch(d, tree) {
    const list = make("div"), box = make("details", "", make("summary", "", make("span", "", d.name), make("span", "note", tree.kind === "topic" ? `${d.articles} article${d.articles === 1 ? "" : "s"}` : String(d.total))), list);
    function paint(page) {
      const items = page.items.map(x => {
        const a = link(tree.kind, x.id, ""); a.append(make("span", "", x.name), ...("articles" in x ? [make("span", "note", String(x.articles))] : []));
        if ("articles" in x) a.lastChild.append(make("span", "only-read", " articles"));
        if (tree.current === x.id) a.setAttribute("aria-current", kind === "article" ? "true" : "page");
        return make("li", "", a);
      });
      const from = page.page * page.size, turns = make("div", "turn");
      if (d.total > page.size) turns.append(make("span", "note", `${from + 1} to ${from + items.length} of ${d.total}`), ...(page.page ? [button("Previous", () => load(page.page - 1))] : []), ...(from + items.length < d.total ? [button("Next", () => load(page.page + 1))] : []));
      list.replaceChildren(items.length ? make("ul", "", ...items) : make("p", "note", "None in this department."), turns);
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
    const form = make("form", "find", make("label", "", "Search the content", words), make("label", "", "Country", where), make("label", "", "Department", team), go);
    form.role = "search";
    form.onsubmit = e => { e.preventDefault(); if (words.value.trim()) visit(HOME, { words: words.value.trim(), market: where.value, department: team.value, kind: asked.kind }); };
    what.onchange = () => visit(HOME, { kind: what.value === "topic" ? "" : what.value, market });
    return make("div", "piece", form, make("div", "find", make("label", "", "Kind", what), ...(tree.made ? [make("p", "note", "Nobody has written topics for this company. These are made from its concepts.")] : []),
      make("nav", "tree", ...tree.departments.map(d => branch(d, tree)))));
  }

  // The list of the kind that is open, and if none is, of the one chosen
  const wanted = at && others ? kind : asked.kind, middle = make("div", "piece");
  const list = () => get("tree", { ...(wanted ? { kind: wanted } : {}), ...(at ? { at } : {}) });
  const treeCome = list().catch(e => { if (e.status !== 400) throw e; return get("tree"); });      // a kind that does not exist: the address is wrong, and the centre says it
  async function fill() {
    try { middle.replaceChildren(...await centre()); } catch (e) { if (e.status === 403) throw e; middle.replaceChildren(failed(e, fill)); }
  }
  const [tree] = await Promise.all([treeCome, fill()]);
  tree.current = tree.at ?? id;
  const side = left(tree), aside = make("details", "side", make("summary", "", "Search or choose from the list"), side);
  const narrow = matchMedia("(max-width: 900px)");
  aside.open = !(at || asked.words) || !narrow.matches;
  narrow.addEventListener("change", () => { aside.open = true; }, { once: true });     // the wide page has nothing to open it with
  side.querySelector("nav").setAttribute("aria-label", "Departments");
  const plural = (n, word) => `${n.toLocaleString("en-GB")} ${word}${n === 1 ? "" : "s"}`;
  box.append(make("h1", "", "Content"), make("p", "", `${plural(tree.articles, "article")} in ${plural(tree.topics, "topic")}. Open any of them to read it.`), newer, make("div", "browse", aside, middle));
}
