// What has changed in a piece and whether it helped: /versions/<kind>/<id>, with ?from= and ?to= for the two that are compared.
// Going back to a version makes a draft. Nothing is published from here.
import { exporter } from "./conversations.js";
import { inVersion } from "./review-dates.js";
import { stopper } from "./stopping.js";
import { button, link, many, marked, sort, table } from "./parts.js";

const HELPED = { better: ["Better", "tag good"], worse: ["Worse", "tag bad"], same: ["Same", "tag"], unknown: ["Not known yet", "tag"], start: ["Starting point", "tag"] };
const COUNTRY = { changes: ["Changes", "tag wait"], added: ["It begins to exist here", "tag good"], gone: ["It stops existing here", "tag bad"], same: ["The same", "tag"], none: ["Does not exist here", "tag"] };
const FIRST = 20;     // rows until somebody asks for all
const written = path => { const [first, ...rest] = path.split("."), language = rest.pop(); return `/words/${first === "words" ? `concept/${encodeURIComponent(rest.join("."))}` : `text/${encodeURIComponent([first, ...rest].join("."))}`}#${language}`; };     // where a word or a fixed text is changed
const day = at => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZoneName: "short" });

export async function show(box, desk, kind, id) {
  const { call, make, address, move, visit, options, say, alive } = desk;
  if (!kind || !id) return void await visit("/history");
  const data = await call("version_list", { kind, card: id }), all = data.versions, asked = new URLSearchParams(location.search), has = n => all.some(v => v.version === n);
  const wrong = make("p", "wrong"), rows = make("div", "stack"), result = make("div", "stack"); wrong.setAttribute("role", "alert");
  const pair = { from: Number(asked.get("from")), to: Number(asked.get("to")) };
  if (!has(pair.from) || !has(pair.to)) [pair.from, pair.to] = [all[1]?.version, all[0].version];

  // ---- The table
  function helped({ helped: h }) {
    const said = h.why ?? (h.n ? `${h.before} right before, ${h.after} now, of the same ${many(h.n, "phrase")}. ${h.model}` : "");
    return [make("span", HELPED[h.state][1], HELPED[h.state][0]), ...(said ? [make("p", "note", said)] : [])];
  }
  function back(v) {
    if (v.in_use) return "";
    if (v.same) return make("span", "note", "It says the same as the one in use");
    if (!v.back) return "";
    const b = button("Go back to this one", async () => {
      b.disabled = true; wrong.textContent = "";
      try { const made = await call("version_restore", { kind, card: id, version: v.version }); await visit(`/drafts/${made.id}`, { kind: made.kind, card: made.card }); } catch (e) { b.disabled = false; wrong.textContent = e.message; wrong.scrollIntoView({ block: "center" }); }
    });
    b.setAttribute("aria-label", `Go back to version ${v.version}`);
    return b;
  }
  function paint(whole) {
    const shown = whole ? all : all.slice(0, FIRST);
    rows.replaceChildren(table(["Version", "What changed", "Who", "Found", "Did it help?", ""], shown.map(v => [
      [make("div", "row", make("b", "", `Version ${v.version}`), ...(v.in_use ? [make("span", "tag good", "In use")] : v.removed ? [make("span", "tag bad", "Removed")] : [])), make("span", "note", day(v.at))],
      [make("p", "", v.what.join(", ")), ...(v.reason ? [make("p", "note", `“${v.reason}”`)] : [])],
      [make("p", "", v.who), ...v.asked.map(x => make("p", "note", `${x}.`)), ...inVersion(v.review), ...(v.draft ? [link("See the change", address(`/reviews/${v.draft}`))] : [])],
      v.found ? [make("p", "", `${v.found.right} of ${v.found.n}`), make("p", "note", `${v.found.model}, ${day(v.found.at)}`)] : make("span", "note", "Not tested"),
      helped(v), back(v)]), "versions"),
    ...(shown.length < all.length ? [button(`Show all ${all.length}`, () => { paint(true); say(many(all.length, "version")); rows.querySelectorAll("tbody tr")[FIRST].querySelector("a, button")?.focus(); })] : []));
  }

  // ---- From one version to another
  const pick = (name, label) => {
    const select = make("select"); options(select, all.map(v => [v.version, `Version ${v.version}${v.in_use ? ", in use" : v.removed ? ", removed" : ""}`]), pair[name]);
    select.onchange = () => { pair[name] = Number(select.value); compare(); };
    return make("label", "field", label, select);
  };
  let turn = 0;
  async function compare(first) {
    const now = ++turn, { from, to } = pair;
    if (!first) move(`/versions/${kind}/${encodeURIComponent(id)}`, { from, to });
    if (from === to) return void result.replaceChildren(make("p", "note", "Choose two different versions."));
    try {
      const got = await call("version_compare", { kind, card: id, from, to }); if (now !== turn || !first && !alive()) return;
      result.replaceChildren(...(got.changes.length ? got.changes.map(c => make("div", "stack tight", make("h3", "", c.name), make("div", "versus", make("div", "", make("h4", "", `Version ${from}`), marked(c.before, "del")), make("div", "", make("h4", "", `Version ${to}`), marked(c.after, "ins"))))) : [make("p", "", "They say the same.")]),
        ...(["topic", "department", "document"].includes(kind) ? [] : [make("h3", "", "By country"), make("dl", "facts", ...got.countries.flatMap(c => [make("dt", "", c.name), make("dd", "", make("span", COUNTRY[c.state][1], COUNTRY[c.state][0]))]))]));
      if (!first) say(`From version ${from} to version ${to}: ${many(got.changes.length, "change")}`);
    } catch (e) { if (now === turn) { result.replaceChildren(make("p", "notice bad", e.message), button("Try again", () => compare())); say(e.message); } }
  }

  const trail = make("nav", "crumbs", kind === "document" ? link("Words and texts", address("/words")) : link("Content", address("/content")), ...(data.removed ? [make("span", "", data.name)] : [link(data.name, address(kind === "document" ? written(id) : `/content/${kind}/${encodeURIComponent(id)}`))])); trail.setAttribute("aria-label", "Where you are");
  paint();
  box.append(make("div", "", trail, make("div", "head", make("div", "", make("h1", "", "What has changed and whether it helped"), make("p", "", data.name), make("p", "note", `${sort(kind)}. ${data.department}${data.removed ? ". Customers do not get it now" : ""}`)), link("All the publications", address("/history"), "button"))),
    ...data.organised.map(o => make("div", "notice", make("p", "", o.says), link("See its versions", address(`/versions/${o.to.kind}/${encodeURIComponent(o.to.id)}`), "button"))),
    make("section", "panel", wrong, rows),
    make("section", "panel", make("h2", "", "From one version to another"), ...(all.length < 2 ? [make("p", "note", "There is only one version.")] : [make("div", "row filters", pick("from", "From"), pick("to", "To")), result])),
    ...(kind === "document" && !id.startsWith("words.") ? [] : [make("section", "panel", make("h2", "", "How we know whether it helped"), make("p", "", "The same phrases are repeated with both versions."), make("p", "note", "They show which topic opens, with the same model and the same program. A difference of one or two phrases, or a small part of them, counts as the same."))]));
  if (["article", "topic", "product", "reason", "action"].includes(kind) && !data.removed) {
    const stop = await stopper(desk, kind, id); if (stop.button) box.querySelector(".head").append(make("div", "row", stop.button)); box.firstElementChild.after(stop.node);
  }
  const effect = await call("quality_effect", { kind, card: id }); if (effect.sides) box.append(around(desk, effect));
  if (data.control) box.append(control(desk, kind, id));
  if (all.length > 1) await compare(true);
}

/** What happened with the piece in the conversations, before and after the version in use */
function around({ make }, { sides: [before, after], version, whole }) {
  const names = [["opened", "Opened it"], ["again", "Asked about it again"], ["handed", "Passed to a person"]], figure = (side, k) => side.opened ? k === "opened" ? many(side.opened, "customer") : `${side[k]} of ${side.opened}` : "No data";
  return make("section", "panel", make("h2", "", "In the conversations, before and after"), make("p", "note", `Customers, in the ${before.days} days before version ${version} and in ${whole ? `the ${after.days} days after` : after.days ? `the ${many(after.days, "day")} since. It is complete after ${before.days}` : "the hours since. It is too soon to compare"}.`),
    table(["", "Before", "After"], names.map(([k, name]) => [name, figure(before, k), figure(after, k)])), make("p", "", "These figures may have changed for other reasons."));
}

/** For independent control: the whole history in a file, and a finding for whoever is in charge of the piece */
function control(desk, kind, id) {
  const { call, make, say } = desk, said = make("p", "wrong"), text = make("textarea"); said.setAttribute("role", "alert"); text.rows = 3; text.maxLength = 2000;
  const send = button("Send the finding", async () => {
    send.disabled = true; said.textContent = "";
    try { await call("trace_remark", { kind, card: id, text: text.value, finding: true }); text.value = ""; say("The finding is sent."); sent.textContent = "Sent. Its owner finds it in “To look at”, and nothing changes by itself."; } catch (e) { said.textContent = e.message; text.focus(); }
    send.disabled = false;
  }), sent = make("p", "note");
  return make("section", "panel", make("h2", "", "Independent control"), make("p", "note", "The file has every version, who wrote and signed it, on what evidence and with which tests."),
    exporter(desk, said, () => ({ what: "piece", kind, card: id }), "Export its history"), make("label", "field", "Note a finding about this piece", text), make("div", "row", send), sent, said);
}
