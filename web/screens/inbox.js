// The inbox: the proposals that wait for this person, in the order in which the server says that they should be looked at, those they sent,
// and what they have to look at without signing. Nothing can be approved from here.
import { and, button, link, many, or, risk, sort, table, when } from "./parts.js";
import { expiring, notice } from "./review-dates.js";
import { clash } from "./sources-clashes.js";
import { stopped } from "./stopping.js";

const TABS = [["sign", "For me"], ["sent", "Sent by me"], ["back", "Sent back"], ["expiring", "Expiring soon"], ["look", "To look at"]];
const NONE = { sent: "Nothing of yours waits for a signature.", back: "Nobody has sent back or rejected anything of yours.", expiring: "Nothing that you look after has to be reviewed in the next 30 days.", look: "Nothing new to look at." };
const AS = { owner: "you are an owner of its department", market: "it changes in a country of yours", risk: "it is high risk", language_reviewer: "you review its language" };

export async function show(box, desk) {
  const { call, make, address, move, visit, options, say, alive } = desk;
  const asked = Object.fromEntries(new URLSearchParams(location.search)), filters = { market: asked.market || "", kind: asked.kind || "", risk: asked.risk || "" };
  const heads = make("div", "head"), tabs = make("div", "tabs"), rows = make("div", "stack wide"), wrong = make("p", "wrong");
  let tab = TABS.some(([k]) => k === asked.tab) ? asked.tab : "sign", data = null;
  wrong.setAttribute("role", "alert"); tabs.setAttribute("role", "group"); tabs.setAttribute("aria-label", "What to see");

  const pick = (name, label, all) => {
    const select = make("select"); options(select, [["", all], ...choices(name)], filters[name]);
    select.onchange = async () => { const was = filters[name]; filters[name] = select.value; try { await load(); say(`${many(data[tab].length, "row")}.`); } catch (e) { filters[name] = select.value = was; wrong.textContent = e.message; } };
    return make("label", "field", label, select);
  };
  const choices = name => name === "market" ? Object.entries(data.markets) : name === "risk" ? [["high", "High"], ["medium", "Medium"], ["low", "Low"]] : [...new Set([...data.kinds, ...(filters.kind ? [filters.kind] : [])])].map(k => [k, sort(k)]);

  async function load() {
    const got = await call("inbox_list", Object.fromEntries(Object.entries(filters).filter(([, v]) => v)));
    if (!alive()) return;
    data = got; wrong.textContent = ""; paint();
  }

  // ---- The proposals
  const page = (r, draft) => r.what === "hint" ? address(`/drafts/${r.id}/check`) : r.what === "setting" ? `${address("/settings")}#request-${r.id}` : r.what === "autonomy" ? address(`/autonomy/${encodeURIComponent(r.action)}`, { market: r.market }) : r.what === "stop_request" ? address(`/content/${(r.request?.piece ?? r).kind}/${encodeURIComponent((r.request?.piece ?? r).card)}`) : address(`/${draft}/${r.id}`);     // a change of settings is decided in their page
  const what = r => [link(r.title, page(r, "reviews")), ...(r.what === "stop_request" ? [make("div", "row", make("span", "tag bad", "Stopped"), make("span", "", `${r.by} asks ${r.asks}`))] : []), make("span", "note", `${and(r.kinds.map(k => sort(k)))}. ${r.ai ? "Proposed by the AI at the request of" : "Proposed by"} ${r.by}`), ...(r.again ? [make("span", "tag wait", "The same text was rejected before")] : [])];
  const due = r => [make("div", "", r.overdue ? make("span", "tag bad", r.due_says) : r.due_says), ...(r.tell.length ? [make("p", "note", `${and(r.tell)} has to be told. Only whoever can sign it decides.`)] : [])];
  const who = r => r.signers.length === 1 ? (r.signers[0].who.length ? or(r.signers[0].who) : "Nobody can now") : make("ol", "", ...r.signers.map(s => make("li", "", s.signed ? `Signed by ${s.signed}` : s.who.length ? or(s.who) : "Nobody can now")));
  const proposals = all => table(["Change", "Risk", "Why it is up here", "Who can sign", "Due"], all.map(r => [what(r), risk(r.risk), r.here, who(r), due(r)]), "inbox");

  // ---- What is not a signature
  const TAG = { clash: "The documents do not agree", lost: "Without a proof", late: "Not published on its day" };
  /** Where two documents do not agree and Risk was asked, or a source with less weight was chosen */
  function unsure(r) {
    const said = make("p", "wrong"), seen = button("I have seen it", async () => { seen.disabled = true; try { await call("inbox_nothing", { what: "clash", clash: r.clash }); await load(); say("Noted."); focus(); } catch (e) { seen.disabled = false; said.textContent = e.message; } }), topic = link("See its topic", address(`/sources/review/${encodeURIComponent(r.topic)}`), "button");
    said.setAttribute("role", "alert");
    if (r.asks) return make("li", "stack tight", make("p", "note", `${r.by} asks Risk and compliance, ${when(r.at)}.`), clash(desk, r.full, async () => { await load(); focus(); }), make("div", "row", topic));
    return make("li", "stack tight", make("div", "row found", make("h3", "", r.title), make("span", "tag other", "The source with less weight")), make("p", "", `${r.by} chose it, ${when(r.at)}. ${r.says}`), ...(r.document ? [make("p", "", "It is supported by ", link(r.document.name, address(`/sources/${r.document.id}`)), ".")] : []), make("div", "row", topic, seen), said);
  }
  const late = r => make("li", "stack tight", make("div", "row found", make("h3", "", link(r.title, address(`/drafts/${r.draft}`))), make("span", "tag bad", TAG.late)), make("p", "", `It was signed for ${r.on.split("-").reverse().join("/")}, and it did not fit any more. Customers still get what they had.`), make("p", "quote", r.why), make("div", "row", link("Open the draft", address(`/drafts/${r.draft}`), "button")));
  function failure(r) {
    const says = r.reading ? "You have been asked to read the reply, because you know its language, and to say whether it is correct."
      : r.back ? `${r.back.by} says that it is not theirs: “${r.back.why}”.` : r.correct === "yes" ? "The reply is correct, so the suspect is the test." : r.cause ? `Cause: ${r.cause.toLowerCase()}.${r.why ? ` “${r.why}”` : ""}` : r.correct === "unknown" ? "Nobody knows yet whether the reply is correct." : "The reply is not correct. The cause is still to be said.";
    return make("li", "stack tight", make("div", "row found", make("h3", "", link(r.title, address(`/experiments/${r.experiment}/${encodeURIComponent(r.item)}`))), make("span", "tag other", "Failure of a test")), make("p", "", says),
      make("p", "note", `${[data.markets[r.markets[0]], when(r.at)].filter(Boolean).join(", ")}.`));
  }
  const check = r => make("li", "stack tight", make("div", "row found", make("h3", "", link(r.title, address(`/drafts/${r.draft}/check`))), make("span", "tag other", "Reserved question")), make("p", "", `${many(r.n, "reserved question")} ${r.n === 1 ? "gets" : "get"} worse with this draft of ${r.by}, who cannot read ${r.n === 1 ? "it" : "them"}. Send it back with a hint.`), make("p", "note", `${when(r.at)}.`));
  function correction(r) {     // of a test, written by somebody else, or one's own that was not accepted
    const what = { form: "a correction of how this test is written", fact: "a correction of the fact that this test asks for", new: "a new question", withdrawal: "to withdraw this question" }[r.changes];
    return make("li", "stack tight", make("div", "row found", make("h3", "", link(r.title, address(`/tests/${encodeURIComponent(r.item)}`))), make("span", "tag other", "Test")),
      make("p", "", r.refused !== null ? `${r.by} did not accept ${what.replace(/^(a|to) /, "your proposal: $1 ")}. “${r.refused}”` : `${r.by} proposes ${what}. It counts once you accept it.${r.why ? ` “${r.why}”` : ""}`), make("p", "note", `${[data.markets[r.markets[0]], when(r.at)].filter(Boolean).join(", ")}.`));
  }
  function restored(r) {
    const said = make("p", "wrong"), seen = button("I have looked at it", async () => { seen.disabled = true; try { await call("stop_seen", { request: r.request }); await load(); say("Noted."); focus(); } catch (e) { seen.disabled = false; said.textContent = e.message; } });
    said.setAttribute("role", "alert");
    return make("li", "stack tight", make("div", "row found", make("h3", "", link(r.title, address(`/content/${r.kind}/${encodeURIComponent(r.card)}`))), make("span", "tag wait", "Emergency restore")), make("p", "", `Version ${r.version} is published again since ${when(r.at)}. ${r.by} asked for it and ${r.signed_by} signed it, without the usual review.`),
      make("p", "note", `“${r.reason}”`), make("div", "row", seen, link("See its versions", address(`/versions/${r.kind}/${encodeURIComponent(r.card)}`))), said);
  }
  /** The original has changed, and a country has its own text */
  const variant = r => make("li", "stack tight", make("div", "row found", make("h3", "", link(`“${r.title}” in ${r.country}`, address(`/markets/${r.kind}/${encodeURIComponent(r.card)}`, { market: r.market }))), make("span", "tag other", "The original has changed")),
    make("p", "", r.decides ? `${r.country} has its own text, and it stays as it is until you decide what is adopted.` : `Nobody has decided what ${r.country} does with the new original${r.who.length ? `. It is for ${or(r.who)}` : ", and nobody reviews that country now"}.`), make("p", "note", `Since ${when(r.at)}.${r.late ? " More than ten working days ago." : ""}`));
  /** Something seen in the conversations that somebody has given to this person */
  const seen = r => make("li", "stack tight", make("div", "row found", make("h3", "", link(r.title, address(`/quality/${r.signal}`))), make("span", "tag other", "Seen in conversations"), ...(r.invented ? [make("span", "tag", "Invented")] : [])), make("p", "", `${r.says}. ${r.known}`),
    ...(r.source ? [make("p", "", "There is a draft with what customers asked, and nobody has written the answer. You are asked which source has it.")] : []), make("p", "note", `${r.self ? "You took it" : `${r.by} gave it to you`}, ${when(r.at)}.`), ...(r.draft ? [make("div", "row", link(r.source ? "Write the answer, with its source" : "See the draft", address(`/drafts/${r.draft}`), "button"))] : []));
  /** What asks this person to decide on the permissions of somebody */
  const access = r => make("li", "stack tight", make("div", "row found", make("h3", "", link(r.title, address(r.person ? `/access/${encodeURIComponent(r.person)}` : "/access"))), make("span", "tag other", r.person ? "Permission" : "Review")), ...(r.notice ? [make("p", "notice", r.notice)] : []),
    make("p", "", r.person ? r.says : `${many(r.n, "permission")} ${r.n === 1 ? "waits" : "wait"} for an answer: keep, reduce or remove.`), ...(r.reason ? [make("p", "quote", r.reason)] : []),
    make("p", "note", r.person ? `${r.by} asked for it, ${when(r.at)}. ${r.decides ? `${r.decides} decides, and you note the answer.` : "You decide."}` : "What nobody answers in 10 working days is suspended."));
  function item(r) {
    if (r.what === "access" || r.what === "access_review") return access(r);
    if (r.what === "expires") return notice(desk, r, async () => { await load(); say("Noted."); focus(); });
    if (r.what === "signal") return seen(r);
    if (r.what === "variant") return variant(r);
    if (r.what === "failure") return failure(r);
    if (r.what === "test") return correction(r);
    if (r.what === "check") return check(r);
    if (r.what === "clash") return unsure(r);
    if (r.what === "late") return late(r);
    if (r.what === "stop") return make("li", "stack tight", stopped(desk, { ...r, name: r.title, id: r.stop }, true), ...(r.late && !r.taken ? [make("p", "note", "Nobody has taken it on in 15 minutes, so whoever covers its owner is told too.")] : []), ...(r.reason ? [make("p", "note", `“${r.reason}”`)] : []));
    if (r.what === "restored") return restored(r);
    const lost = r.what === "lost";
    const said = make("p", "wrong"), why = make("textarea"), change = r.what === "change", asks = r.what === "question", finding = r.what === "finding", key = finding ? { what: "finding", finding: r.finding } : change ? { what: "change", draft: r.draft } : asks ? { what: "question", question: r.question } : lost ? { what: "lost", lost: r.lost } : { what: "report", kind: r.kind, card: r.card, market: r.market, fault: r.fault };
    const send = button(asks || finding ? "Send the answer" : "Nothing to change", () => act(() => call("inbox_nothing", { ...key, reason: why.value }), async () => { await load(); say("Noted, with your reason."); focus(); })), ask = make("div", "stack boxed", make("label", "field", finding ? "What follows from it" : asks ? "What it means, for whoever reviews it" : "Why there is nothing to change", why), make("div", "row", send, button("Cancel", () => { ask.hidden = true; no.focus(); }, "plain")));
    const no = button(asks || finding ? "Answer it" : "Nothing to change", () => { ask.hidden = false; why.focus(); }), draft = button("Create a draft", () => act(() => call("inbox_draft", key), d => visit(`/drafts/${d.id}`, { kind: d.kind, card: d.card })));
    const all = [draft, no, send];
    ask.hidden = true; why.rows = 2; why.maxLength = 2000; said.setAttribute("role", "alert");
    async function act(work, then) {
      for (const b of all) b.disabled = true; said.textContent = "";
      try { await then(await work()); } catch (e) { for (const b of all) b.disabled = false; said.textContent = e.message; if (e.status === 409) said.append(" ", button("See how it is now", () => load().catch(x => { said.textContent = x.message; }))); }
    }
    const name = change ? link(r.title, address(`/reviews/${r.draft}`)) : asks ? link(r.title, address(`/words/text/${encodeURIComponent(r.text)}`)) : r.card && r.can_draft ? link(r.title, address(`/content/${r.kind}/${encodeURIComponent(r.card)}`, { market: r.market })) : r.title;
    if (finding) return make("li", "stack tight", make("div", "row found", make("h3", "", r.card && r.can_draft ? link(r.title, address(`/content/${r.kind}/${encodeURIComponent(r.card)}`)) : r.title), make("span", "tag other", "Finding")), make("p", "", `${r.by}, of independent control, ${when(r.at)}:`), make("p", "quote", r.text),
      make("p", "note", "It changes nothing by itself. Say what follows from it."), make("div", "row", ...(r.can_draft ? [draft] : []), no), ask, said);
    const about = change ? [make("p", "", `Already published with another person's signature, ${when(r.at)}. You are told because ${and(r.keys.map(k => AS[k]))}.`), make("p", "note", `“${r.reason}”`)]
      : asks ? [make("p", "", `${r.by}, who reviews ${r.language}, does not understand the original: “${r.original}”`), make("p", "quote", r.note)]
      : lost ? [make("p", "quote", r.text), make("p", "", `${r.why === "removed" ? `This sentence has lost its proof: “${r.document ?? "its document"}” does not say it any more` : `Without a source that rules: “${r.document ?? "its document"}” does not rule any more`}${r.country ? `, in ${r.country}` : ""}. It is still published.`)]
      : [...(r.harm ? [make("p", "wrong", "It can do harm now, says whoever reported it.")] : []), make("p", "", `${many(r.n, "report")}${r.care ? `, ${r.care === r.n ? "all" : r.care} from human agents,` : ""} ${r.country ? `in ${r.country}` : "from somebody who did not say their country"}: “${r.says}”. The last one, ${when(r.at)}.`), ...r.notes.map(t => make("p", "quote", t)), ...(r.hidden ? [make("p", "note", `${many(r.hidden, "note")} in their own words, for whoever may read conversations.`)] : [])];
    return make("li", "stack tight", make("div", "row found", make("h3", "", name), make("span", "tag other", change ? "Published change" : asks ? "Question" : lost ? TAG.lost : "Report"), ...(change ? [risk(r.risk)] : [])), ...about,
      make("div", "row", ...(r.can_draft ? [draft] : asks ? [link("Change the original", address(`/words/text/${encodeURIComponent(r.text)}`), "button")] : change || r.card ? [] : [link("Write a new piece", address("/drafts/new"), "button")]), no), ask, said);
  }
  const back = r => [[link(r.title, page(r, "drafts")), make("span", "note", and(r.kinds.map(k => sort(k))))], make("span", "tag bad", r.state === "returned" ? "Sent back" : "Rejected"), `“${r.reason ?? ""}”`, r.by, when(r.at)];

  function focus() { (rows.querySelector("a, button") ?? tabs.querySelector("[aria-pressed=true]")).focus(); }

  function paint() {
    const { totals, risks, away } = data, n = totals.sign, all = data[tab], filtered = Object.values(filters).some(Boolean);
    const next = data.sign[0], counted = Object.entries(risks).filter(([, x]) => x).map(([k, x]) => `${x} ${k} risk`);
    heads.replaceChildren(make("div", "", make("h1", "", n ? `${many(n, "proposal")} ${n === 1 ? "waits" : "wait"} for your signature` : "Nothing waits for your signature"),
      make("p", "note", [n && `${counted.join(", ")}.`, away.length && data.signs && `If you are away, ${or(away)} ${n || away.length === 1 ? "signs" : "sign"}.`, !data.signs && "You do not sign changes. Here is what became of those you proposed."].filter(Boolean).join(" "))),
      ...(next ? [link("Review the next one", page(next, "reviews"), "button main")] : []));
    const focused = tabs.contains(document.activeElement) && document.activeElement.dataset.tab;
    tabs.replaceChildren(...TABS.map(([k, name]) => { const b = button(`${name} (${totals[k]})`, () => { tab = k; paint(); say(`${name}: ${many(data[k].length, "row")}.`); }); b.dataset.tab = k; b.setAttribute("aria-pressed", k === tab); return b; }));
    if (focused) tabs.querySelector(`[data-tab=${focused}]`).focus();
    move("/inbox", { tab: tab === "sign" ? "" : tab, ...filters });
    const none = filtered && totals[tab] ? "Nothing with these filters." : tab !== "sign" ? NONE[tab] : data.signs ? "Nothing waits for your signature." : "You do not sign changes. Ask the access administrator if you should.";
    rows.replaceChildren(...(tab === "look" && all.length ? [make("p", "note", all.some(r => r.what === "access" || r.what === "access_review") ? "You are asked to decide on some permissions. The rest, if there is more, are things that are yours to know, or that somebody says are wrong." : all.some(r => r.what === "test" && r.refused === null) ? "Some tests wait for you to accept them. The rest are things that are yours to know, or that somebody says are wrong." : all.some(r => r.what === "variant" && r.decides) ? "Where an original has changed, you decide what your country says. The rest are things that are yours to know, or that somebody says are wrong." : "Nobody waits for you here: these are things that are yours to know, or that somebody says are wrong.")] : tab === "expiring" && all.length ? [make("p", "note", "What customers ask about most goes first. “Still correct” keeps the text and gives it another date.")] : tab === "sign" && all.length ? [make("p", "note", "Each proposal is decided in its own page, with the before and after in front of you. Nothing can be approved from this list.")] : []),
      !all.length ? make("div", "empty", make("p", "", none), ...(filtered ? [button("Remove the filters", async () => { for (const k in filters) filters[k] = ""; for (const s of bar.querySelectorAll("select")) s.value = ""; await load().catch(e => { wrong.textContent = e.message; }); })] : []))
        : tab === "look" ? make("ul", "rows", ...all.map(item)) : tab === "back" ? table(["Change", "What happened", "Why", "Who decided", "When"], all.map(back), "inbox") : tab === "expiring" ? make("ul", "rows", ...all.map(r => expiring(desk, r, () => data.review, async () => { await load(); focus(); }))) : proposals(all));
  }

  await load();
  const bar = make("div", "row filters", pick("market", "Country", "All"), pick("kind", "Kind of piece", "All"), pick("risk", "Risk", "All"));
  box.append(heads, make("div", "stack", tabs, bar), wrong, rows);
}
