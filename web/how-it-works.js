// How it works: the documentation of docs/, with its contents and a search at the side. It also opens when no company is loaded.
// /how-it-works/tour is how-it-works.html, one file that also opens by itself, without a server.
import { render } from "./markdown.js";

const TOUR = ["top", "idea", "life", "graph", "cards", "reads", "gate", "person", "wrong", "rag", "machine", "known", "change", "faq"];      // its parts were at /how-it-works, and somebody may have saved a link
const COVERS = [["code", "Files"], ["tests", "Tests"], ["calls", "Calls"], ["tables", "Tables"], ["permissions", "Permissions"], ["settings", "Settings"], ["kinds", "Kinds of piece"], ["commands", "Commands"], ["variables", "Environment variables"], ["jobs", "Work in the background"]];
const OWN = { home: "/", "how-it-works": "" };      // where a page of the web is, if it is not at its name
let scripts = [];

export async function show(box, desk, ...rest) {
  scripts = [];
  if (rest[0] === "tour" || !rest.length && TOUR.includes(location.hash.slice(1))) return tour(box, desk);
  const { make } = desk, path = rest.join("/") || "start", to = (page, hash = "") => desk.address(`/how-it-works${page === "start" ? "" : `/${page}`}`) + hash;
  const answer = await fetch("/docs/index.json");
  if (!answer.ok) throw new Error("The documentation did not come. Is the folder docs next to server.py?");
  const { alone, sections } = await answer.json(), pages = [...alone, ...sections.flatMap(s => s.groups.flatMap(g => g.pages.map(p => ({ ...p, section: s, group: g.name })))) ], page = pages.find(p => p.path === path);
  side(desk, alone, sections, pages, path, to);
  if (!page) throw Object.assign(new Error("The documentation has no such page. Look for it in the contents."), { status: 400 });

  const link = (text, href, cls = "") => { const a = make("a", cls, text); a.href = href; return a; };
  const crumbs = make("nav", "crumbs", ...(path === "start" ? [] : [link("How it works", to("start"))]), ...(page.section ? [make("span", "", `${page.section.name}, ${page.group.toLowerCase()}`)] : []));
  crumbs.setAttribute("aria-label", "Where this page is");
  const head = make("div", "head cover", make("div", "", crumbs, make("h1", "", page.title), make("p", "note", page.summary || ""))), name = path.startsWith("screens/") ? path.slice(8) : null;
  if (name && desk.company && OWN[name] !== "") { const open = link("Open this page", name === "chat" ? "/chat" : desk.address(OWN[name] || `/${name}`), "button"); head.append(open); }
  const doc = make("article", "doc");
  box.append(head, doc);
  if (page.pending) {
    doc.append(make("p", "notice", "This page is not written yet."));
    if (page.features.length) doc.append(make("h2", "", "What it will explain"), make("ul", "", ...page.features.map(x => make("li", "", x))));
    return;
  }
  const file = await fetch(`/docs/${path}.md`);
  if (!file.ok) throw new Error("This page of the documentation did not come.");
  doc.append(...render((await file.text()).replace(/^---\n.*?\n---\n/s, ""), path, to));
  const facts = COVERS.filter(([key]) => page.covers[key]).flatMap(([key, text]) => [make("dt", "", text), make("dd", "", ...page.covers[key].flatMap((x, i) => [i ? ", " : "", make("code", "", x)]))]);
  if (facts.length) doc.append(make("h3", "", "What this page covers"), make("dl", "facts", ...facts));
}

export const shown = () => document.querySelector(".how")?.append(...scripts);     // they look for the page in the document

function side(desk, alone, sections, pages, path, to) {     // the contents; or, while somebody looks for something, what has been found
  const { make } = desk, input = make("input"), found = make("div"), form = make("form", "stack", make("label", "field", make("span", "", "Search the documentation"), input)), asked = new URLSearchParams(location.search).get("q") || "";
  const item = (p, more = "") => { const a = make("a", "", make("span", "", p.title, ...(more ? [make("span", "note small", make("br"), more)] : [])), ...(p.pending ? [make("span", "", "To write")] : [])); a.href = to(p.path); if (p.path === path) a.setAttribute("aria-current", "page"); return make("li", "", a); };
  const tourLink = make("a", "", make("span", "", "The interactive tour")); tourLink.href = desk.address("/how-it-works/tour");
  const contents = [make("ul", "list", ...alone.map(p => item(p)), make("li", "", tourLink)), ...sections.map(s => {
    const fold = make("details", "fold", make("summary", "", s.name), ...s.groups.flatMap(g => [make("p", "note small", g.name), make("ul", "list", ...g.pages.map(p => item(p)))]));
    fold.open = path.startsWith(`${s.id}/`); return fold;
  })];
  const look = () => {
    const words = input.value.toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) return found.replaceChildren(...contents);
    const best = pages.map(p => {      // a page is found by what it is called, and by what its headings, its bold names and its features say
      const inside = [p.summary || "", ...(p.also || []), ...(p.headings || []).map(h => h.text), ...(p.labels || []), ...(p.features || [])], all = [p.title, ...inside].join("\n").toLowerCase();
      return { p, points: words.every(w => all.includes(w)) ? 1 + 5 * words.filter(w => p.title.toLowerCase().includes(w)).length + (p.pending ? 0 : 2) : 0, where: inside.find(x => words.every(w => x.toLowerCase().includes(w))) || "" };
    }).filter(x => x.points).sort((a, b) => b.points - a.points).slice(0, 20);
    found.replaceChildren(make("p", "note", best.length ? `${best.length === 1 ? "1 page" : `${best.length} pages`}` : "Nothing says that. Try another word."), make("ul", "list", ...best.map(x => item(x.p, x.where.length > 90 ? `${x.where.slice(0, 90)}…` : x.where))));
  };
  input.type = "search"; input.value = asked; input.oninput = () => { look(); desk.move(location.pathname, { q: input.value }); };
  form.onsubmit = e => { e.preventDefault(); found.querySelector("a")?.click(); };
  look(); desk.side("Contents", [form, found], !!asked);
}

async function tour(box, { make, side }) {
  const answer = await fetch("/static/how-it-works.html");
  if (!answer.ok) throw new Error("how-it-works.html did not come. Is it next to server.py?");
  const file = new DOMParser().parseFromString(await answer.text(), "text/html"), main = file.querySelector("main");
  scripts = [...file.querySelectorAll("script")].map(old => { const s = make("script"); s.type = old.type; s.id = old.id; s.textContent = old.textContent; return s; });
  side("On this page", [file.querySelector(".side nav")]);
  box.append(make("div", "how", ...main.childNodes)); box.firstChild.prepend(file.getElementById("own"));
}
