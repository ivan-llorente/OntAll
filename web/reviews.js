// Signing the changes: /reviews (what waits for you) and /reviews/<draft>, with the before and the after. Whoever wrote a change never signs it.
import { raise, signers } from "./drafts-ask.js";
import { button, link, marked, origin, reasons, risk } from "./parts.js";

const when = at => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZoneName: "short" });
const and = names => new Intl.ListFormat("en-GB").format(names);
const many = (n, word) => `${n.toLocaleString("en-GB")} ${word}${n === 1 ? "" : "s"}`;
const AS = { owner: "You are an owner of its department", market: "It changes in a country of yours", risk: "It is high risk" };
const ENDED = { approve: "Approved", send_back: "Sent back", reject: "Rejected" };

export async function show(box, desk, id) {
  return id ? one(box, desk, Number(id)) : list(box, desk);
}

function crumbs({ make, address }, ...more) {
  const trail = make("nav", "crumbs", link("Content", address("/content")), link("To review", address("/reviews")), ...more); trail.setAttribute("aria-label", "Where you are");
  return trail;
}

// ---- What waits for this person
async function list(box, { call, make, address }) {
  const { sign, look, signs } = await call("review_list");
  const table = (heads, rows) => make("div", "table", make("table", "", make("thead", "", make("tr", "", ...heads.map(x => { const th = make("th", "", x); th.scope = "col"; return th; }))), make("tbody", "", ...rows.map(([d, ...cells]) => {
    const th = make("th", "title", link(d.title, address(`/reviews/${d.id}`))); th.scope = "row";
    return make("tr", "", th, ...cells.map((x, n) => { const td = make("td", "", x); td.dataset.of = heads[n + 1]; return td; }));
  }))));
  box.append(make("div", "", crumbs({ make, address }), make("div", "head", make("div", "", make("h1", "", "To review"), make("p", "note", "A change reaches customers when somebody who did not write it signs it.")))),
    make("section", "panel", make("h2", "", `For you to sign (${sign.length})`), sign.length ? table(["Change", "Risk", "Why", "Sent by", "Sent"], sign.map(d => [d, risk(d.risk), d.why, d.by, when(d.at)]))
      : make("p", "", signs ? "Nothing waits for your signature." : "You do not sign changes. Ask the access administrator if you should.")),
    make("section", "panel", make("h2", "", `To look at (${look.length})`), make("p", "note", "Already published with another person's signature. They are told to you because they are yours too."),
      look.length ? table(["Change", "Risk", "Why you", "Published"], look.map(d => [d, risk(d.risk), and(d.keys.map(k => AS[k])), when(d.at)])) : make("p", "", "Nothing new.")));
}

// ---- One change
async function one(box, desk, id) {
  const { call, make, address, visit, say, alive } = desk;
  const top = make("div", "stack"), page = make("div", "stack wide");
  let data = await call("review_get", { draft: id }), news = null;

  async function again() { data = await call("review_get", { draft: id }); if (alive()) paint(); }

  function piece(p) {
    const old = data.draft.state === "published", names = p.state === "new" ? [] : [old ? "Before" : "Published now"], says = { new: "New", removed: "It is removed", changed: "Changed" };
    const changes = p.changes.map(c => {
      const sides = [...names.map(n => make("div", "", make("h4", "", n), marked(c.before, "del"))), ...(p.state === "removed" ? [] : [make("div", "", make("h4", "", old ? "After" : "Proposed"), marked(c.after, p.state === "new" ? "span" : "ins"))])];
      return make("div", "stack tight", make("h3", "", c.name), make("div", sides.length > 1 ? "versus" : "", ...sides));
    });
    const country = { changes: ["Takes the change", "tag wait"], gone: ["It stops existing here", "tag bad"], same: ["Does not change", "tag"], none: ["Does not exist here", "tag"] };
    return make("section", "panel", make("div", "row", make("h2", "", p.name), make("span", "tag", says[p.state]), make("span", "note", `${p.kind[0].toUpperCase()}${p.kind.slice(1)}, ${p.department}`)), ...changes,
      make("h3", "", "What proves it"), p.sources.length ? origin(p.sources) : make("p", "", "Without a source"), ...p.unsourced.filter(x => x.field !== "source").map(x => make("p", "note", x.text.split(". ")[0] + ".")),
      make("h3", "", "By country"), make("ul", "links", ...p.countries.map(c => make("li", "row", make("span", "", c.name), make("span", country[c.state][1], c.state === "same" && c.own ? "Has its own, does not change" : country[c.state][0])))),
      make("p", "", link("See the piece in Content", address(`/content/${p.kind}/${encodeURIComponent(p.id)}`))));
  }
  function tested(t) {
    if (t.state === "none") return make("section", "panel", make("h2", "", "Test"), make("p", "", t.says));
    const line = (name, x) => x.after.n || x.before.n ? [make("li", "", `${name}: ${x.before.right} of ${x.before.n} phrases before, ${x.after.right} of ${x.after.n} now. ${x.better} better, ${x.worse} worse, ${x.unclear} not clear.`)] : [];
    const a = t.answers;
    return make("section", "panel", make("h2", "", "Test"), make("ul", "", ...line("Found", t.found), ...line("Neighbouring topics", t.others),
      ...(a.n ? [make("li", "", `${many(a.n, "answer")} compared by a person: ${a.better} better, ${a.same} the same, ${a.worse} worse${a.waiting ? `, ${a.waiting} without an opinion` : ""}.`)] : [])),
      ...(t.losses ? [make("div", "notice", make("p", "", `${many(t.losses, "thing")} ${t.losses === 1 ? "gets" : "get"} worse. ${t.accepted_loss ? `${t.accepted_by} accepts it: “${t.accepted_loss}”` : ""}`))] : []),
      make("p", "note", `A simulation with ${t.model}, ${when(t.at)}, against ${t.against}.`), make("p", "", link("See the whole test", address(`/drafts/${id}`))));
  }

  function decide() {
    const wrong = make("p", "wrong"), why = make("textarea"), send = button("", () => go(how, why.value), ""), ask = make("div", "stack boxed", make("label", "field", "", why), make("div", "row", send, button("Cancel", () => { ask.hidden = true; from?.focus(); }, "plain")));
    let how = null, from = null; ask.hidden = true; why.rows = 3; why.maxLength = 2000; wrong.setAttribute("role", "alert");
    async function go(decision, reason) {
      for (const b of all) b.disabled = true; send.disabled = true; wrong.textContent = "";
      try {
        data = await call("review_decide", { draft: id, revision: data.draft.revision, decision, ...(reason ? { reason } : {}) });
        news = decision === "send_back" ? "Sent back to whoever wrote it, with your reason." : decision === "reject" ? "Rejected." : data.release ? `Published. Customers get it from now on: it is release ${data.release}.` : "Signed by you. Somebody else has to sign too. It does not reach customers yet.";
        paint(); say(news); scrollTo(0, 0);
      } catch (e) {
        for (const b of all) b.disabled = false; send.disabled = false; wrong.textContent = e.message;
        if (e.status === 409) { const see = button("See how it is now", () => again().catch(x => { wrong.textContent = x.message; })); wrong.append(" ", see); }
      }
    }
    const reason = (decision, text) => e => { how = decision; from = e.currentTarget; ask.querySelector("label").firstChild.textContent = text; send.textContent = decision === "reject" ? "Reject it" : "Send it back"; ask.hidden = false; why.focus(); };
    const change = button("Edit", () => visit(`/drafts/${id}`, { edit: 1 }));
    const all = [button("Approve", () => go("approve")), ...(data.edit ? [change] : []), button("Send back", reason("send_back", "What has to be put right")), button("Reject", reason("reject", "Why it is rejected"))];
    return make("section", "panel decide", make("h2", "", "Your decision"), make("p", "", data.signers.length === 1 ? "Your signature is enough: it is published at once." : `${data.signers.length} different people have to sign. It is published with the last signature. You will see what the others say when you have decided.`),
      make("div", "row", ...all), ...(data.edit ? [make("p", "note", "If you edit, you become an author and somebody else signs.")] : []), ask, wrong);
  }

  function paint() {
    const { draft, request, pieces } = data, state = { in_review: ["Waiting for a signature", "tag wait"], published: ["Published", "tag good"], returned: ["Sent back", "tag bad"], rejected: ["Rejected", "tag bad"], discarded: ["Discarded", "tag"], open: ["Being written", "tag"] }[draft.state], said = [];
    if (news) said.push(make("p", "notice good", news));
    if (request.stuck && draft.state === "in_review") said.push(make("p", "notice bad", request.stuck));
    if (data.look) {
      const seen = button("I have looked at it", async () => { seen.disabled = true; try { await call("review_seen", { draft: id }); await again(); say("Noted."); } catch (e) { seen.disabled = false; say(e.message); } });
      said.push(make("div", "notice", make("p", "", "It was published with another person's signature, and it is yours too. If something is wrong, open the piece and propose another change."), seen));
    }
    if (["open", "discarded"].includes(draft.state)) said.push(make("p", "notice", `${request.says} It is not what somebody was asked to sign any more.`));
    if (data.author && draft.state === "in_review") said.push(make("p", "notice", "You have edited this draft, so somebody else signs it."));
    top.replaceChildren(...said);
    page.replaceChildren(
      make("section", "panel", make("div", "row", risk(data.risk), make("span", "note", `Asked by ${request.by}, ${when(request.at)}`)), reasons(data.why, pieces.length > 1), make("p", "quote", request.reason), ...(data.raise.length ? [raise(desk, id, data.raise, again)] : [])),
      ...pieces.map(piece), tested(data.test),
      ...(data.can ? [decide()] : [make("section", "panel", make("h2", "", "Signatures"), ...(draft.state === "in_review" ? [make("p", "", "It waits for:"), signers(data.signers)] : []),
        ...(data.decided.length ? [make("ul", "rows", ...data.decided.map(s => make("li", "row", make("span", "", `${ENDED[s.decision]} by ${s.by}`), ...(s.reason ? [make("span", "", `“${s.reason}”`)] : []), make("span", "note push", when(s.at)))))] : []),
        ...(data.told.length ? [make("p", "note", `${and(data.told)} ${data.told.length === 1 ? "was" : "were"} told.`)] : []))]));
    head.replaceChildren(make("div", "", make("h1", "", draft.title), make("p", "row", make("span", state[1], state[0]), make("span", "note", `Draft, revision ${draft.revision}. Written by ${and(draft.authors) || "the AI"}.`))), link("Open the draft", address(`/drafts/${id}`), "button"));
  }
  const head = make("div", "head"); paint();
  box.append(make("div", "", crumbs(desk), head), top, page);
}
