// The map of topics, /topics (?department=, ?page=), and two articles face to face, /topics/compare?a=&b=. Nothing here calls a model.
import { and, button, link, many, table, when } from "./parts.js";
import { follow, keep, one, under, unready } from "./suggested.js";

export async function show(box, desk, id) {
  if (id && id !== "compare") throw Object.assign(new Error("There is no such page. Open the topic map."), { status: 400 });
  return id ? compare(box, desk) : map(box, desk);
}
const LOOK = { overlap: "Overlaps with", same: "Fact repeated in", contradict: "Contradicts something in" };

// ---- The map
async function map(box, desk) {
  const { call, make, address, move, options, say } = desk, asked = new URLSearchParams(location.search);
  const at = { department: asked.get("department") || undefined, page: Math.max(0, Math.trunc(Number(asked.get("page"))) || 0) }, pick = make("select"), add = make("div", "row"), figures = make("div"), rows = make("div", "stack"), aside = make("div");
  let data, focus = false;
  const load = follow(desk, "topic_map", () => at, got => {
    if (got.state === "error") { rows.replaceChildren(unready(got, load)); return say(got.error); }
    data = got; paint(); if (focus) { focus = false; say(heading()); }
  });
  const heading = () => { const d = data.departments.find(x => x.id === data.department); return `${d.name}: ${many(d.topics, "topic")}${!d.topics ? "" : !d.without ? ", and all have some question" : d.topics === 1 ? ", and it has no question" : `, and ${d.without} ${d.without === 1 ? "has" : "have"} no question`}`; };
  function go(change) { Object.assign(at, change); focus = true; move("/topics", { department: at.department, page: at.page || "" }); load(); }

  function looks(t) {
    const all = t.look.map(x => x.rule === "covers" ? under("The description falls short", 5, () => one(desk, x.suggestion, load)) : link(`${LOOK[x.rule]} “${x.with.name}”`, address("/topics/compare", { a: x.a, b: x.b }), "ask"));
    if (!t.questions && !t.phrases) all.push(make("span", "tag", "Not tested"));
    if (data.state === "working") all.push(make("span", "note", "Being worked out"));
    return [all.length ? make("div", "stack tight", ...all) : make("span", "note", "Nothing")];
  }
  function paint() {
    const all = data.departments.reduce((n, d) => n + d.topics, 0), without = data.departments.reduce((n, d) => n + d.without, 0), from = data.page * data.size, metric = (n, name) => make("div", "", make("dt", "", name), make("dd", "", n));
    options(pick, data.departments.map(d => [d.id, `${d.name} (${d.topics})`]), data.department);
    add.replaceChildren(...(data.write ? [link("Add a topic", address("/drafts/new", { kind: "topic" }), "button main")] : []));
    figures.replaceChildren(make("dl", "metrics", metric(all.toLocaleString("en-GB"), "topics"), metric(`${without.toLocaleString("en-GB")} of ${all.toLocaleString("en-GB")}`, "without a test question")));
    const lines = data.rows.map(t => [[link(t.name, address(`/content/topic/${encodeURIComponent(t.id)}`))], t.covers, String(t.articles), t.questions || t.phrases ? [t.questions, t.phrases].map((n, i) => n ? many(n, i ? "phrase" : "question") : "").filter(Boolean).join(", ") : "None", looks(t)]);
    rows.replaceChildren(make("h2", "", heading()), ...(["working", "ready"].includes(data.state) ? [] : [unready(data, load)]), ...(data.made ? [make("p", "note", "Nobody has written topics for this company. These are made from its concepts.")] : []),
      lines.length ? table(["Topic", "What the assistant reads", "Articles", "Test questions and phrases", "What to look at"], lines, "topics") : make("p", "", from ? "There are no more topics here." : "This department has no topics."),
      ...(data.total > data.size || from ? [make("div", "turn", make("span", "note", `${lines.length ? `${from + 1} to ${from + lines.length}` : "None"} of ${data.total}`), ...(from ? [button("Previous", () => go({ page: at.page - 1 }))] : []), ...(from + lines.length < data.total ? [button("Next", () => go({ page: at.page + 1 }))] : []))] : []),
      make("p", "note", "Not tested does not mean that it is wrong: it means that we do not know."));
    aside.replaceChildren(...(data.aside.length ? [make("details", "fold", make("summary", "", `Set aside (${data.aside.length})`), make("ul", "rows", ...data.aside.map(x => {
      const wrong = make("p", "wrong"), back = button("Bring it back", async () => { back.disabled = true; try { await call("suggestion_set", { id: x.id, state: "open", was: x.state }); say("It is back."); await load(); } catch (e) { back.disabled = false; wrong.textContent = e.message; } });
      wrong.setAttribute("role", "alert");
      return make("li", "row", make("div", "", make("p", "", x.says), make("p", "note", `${x.state === "fine" ? "It is fine as it is" : "Not now"}, said by ${x.by}, ${when(x.at)}.${x.reason ? ` “${x.reason}”` : ""}`), wrong), ...(x.can ? [make("div", "push", back)] : []));
    })))] : []));
  }
  pick.onchange = () => go({ department: pick.value, page: 0 });
  await load();
  const trail = make("nav", "crumbs", link("Content", address("/content"))); trail.setAttribute("aria-label", "Where you are");
  box.append(make("div", "", trail, make("div", "head", make("div", "", make("h1", "", "Topic map"), make("p", "note", "The assistant chooses the topic by reading its name, its description and its concepts. If they cannot be told apart, it may open the wrong one.")), add)),
    figures, make("label", "field narrow", "Department", pick), rows, aside);
}

// ---- Two articles, face to face
async function compare(box, desk) {
  const { call, make, address, visit, say } = desk, asked = new URLSearchParams(location.search), ids = { a: asked.get("a"), b: asked.get("b") }, page = make("div", "stack wide"), wrong = make("p", "wrong"); wrong.setAttribute("role", "alert");
  let data = await call("topic_pair", ids);
  async function trying(b, work) { b.disabled = true; wrong.textContent = ""; try { await work(); } catch (e) { b.disabled = false; wrong.textContent = e.message; } }
  async function again() { data = await call("topic_pair", ids); if (desk.alive()) { paint(); page.querySelector("#twin")?.focus(); } }
  const open = (text, piece, path, more) => { const b = button(text, () => trying(b, async () => visit(`/drafts/${(await call("draft_open", piece)).id}${path}`, more))); return b; };
  const versus = (...sides) => make("div", "versus", ...sides.map(x => make("div", "", ...x)));

  function paint() {
    const { a, b, twin } = data, both = [a, b], topics = both.map(x => x.topic), first = topics.find(t => t.change), mine = both.find(x => x.change);
    const groups = new Map(); for (const c of data.countries) { const key = JSON.stringify([c.a, c.b]); groups.set(key, [...(groups.get(key) ?? []), c]); }
    const said = x => x ? [make("p", "said-text", x.answer), ...(x.own ? [make("span", "tag other", "Its own answer")] : [])] : [make("p", "note", "It does not exist here.")];
    const clarify = data.apart && first && open("Clarify the descriptions", { kind: first.kind, card: first.id }, "", { kind: first.kind, card: first.id, with: topics.find(t => t !== first).id });
    const join = mine && open("Join them, country by country", { kind: "article", card: mine.id }, "/reorganise", { card: mine.id, op: "join", with: both.find(x => x !== mine).id });
    const stop = button("Stop warning", () => trying(stop, async () => { await call("twin_remove", ids); await again(); say("They are not linked any more."); }));
    const kept = twin && make("div", "notice good", make("p", "", `${twin.by} linked them, ${when(twin.at)}. If a change makes their figures different, whoever signs it sees it and a suggestion appears.${twin.differ.length ? ` In ${and(twin.differ)} one of them already gave figures that the other does not: you are only warned if there are more.` : ""}`), ...(mine ? [stop] : []));
    if (kept) { kept.id = "twin"; kept.tabIndex = -1; }
    page.replaceChildren(...(kept ? [kept] : []),
      ...(data.apart ? [make("section", "panel", make("h2", "", "What the assistant reads of each topic"), versus(...topics.map(t => [make("h3", "", link(t.name, address(`/content/topic/${encodeURIComponent(t.id)}`))), make("p", "quote", t.covers), make("p", "note", t.department)])),
        ...data.tested.map(t => make("p", "notice", t)), make("p", "note", data.asked && !data.tested.length ? "In the last test, no phrase of one opened the other." : "The system sees that the texts are alike. It does not know whether the assistant gets confused until you test it."),
        make("ul", "links", ...topics.map(t => make("li", "", link(`How “${t.name}” is found`, address(`/finding/${encodeURIComponent(t.id)}`))))))] : []),
      make("section", "panel", make("h2", "", "What each article answers"), versus(...both.map(x => [make("h3", "", link(x.name, address(`/content/article/${encodeURIComponent(x.id)}`))), ...(data.apart ? [] : [make("p", "note", x.topic.name)])])),
        ...[...groups.values()].map(all => make("div", "stack tight", make("h4", "part", all.length === data.countries.length ? "Every country" : and(all.map(c => c.name))), versus(said(all[0].a), said(all[0].b)), ...(all[0].figures ? [make("p", "", make("span", "tag wait", "Different figures"), ` ${[all[0].figures.a, all[0].figures.b].map((x, n) => x.length ? `${n ? "The second" : "The first"} says ${and(x)}.` : "").filter(Boolean).join(" ")}`)] : [])))),
      make("section", "panel", make("h2", "", "What you can do"), ...(data.loses.length ? [make("p", "notice", `If you join them without looking, ${and(data.loses)} ${data.loses.length === 1 ? "loses its answer" : "lose their answer"}.`)] : []),
        ...(clarify || mine ? [make("div", "row", ...(clarify ? [clarify] : []), ...(mine && !twin ? [keep(desk, data, trying, again)] : []), ...(join ? [join] : []))] : [make("p", "", "You can read them, but not change them.")]),
        ...(mine && !twin ? [make("p", "note", "The warning looks at amounts, rates, dates and deadlines. It does not notice other differences.")] : []), wrong));
  }
  paint();
  const trail = make("nav", "crumbs", link("Content", address("/content")), link("Topic map", address("/topics"))); trail.setAttribute("aria-label", "Where you are");
  box.append(make("div", "", trail, make("div", "head", make("div", "", make("h1", "", data.twin ? "Two linked articles" : data.apart ? "Two topics that overlap" : "Two articles, face to face")))), page);
}
