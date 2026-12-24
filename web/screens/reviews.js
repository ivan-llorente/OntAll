// The review of a proposal, /reviews/<draft>: what changes, what proves it, what the chat would answer, whom it affects and, after all that, the decision.
// The AI gives no opinion here, and the four ways to decide weigh the same.
import { joined, raise, rejected, signers } from "./drafts-ask.js";
import { forSigner } from "./drafts-check.js";
import { forSigner as rules } from "./policies.js";
import { chooser, chosen } from "./review-dates.js";
import { solves, stopped } from "./stopping.js";
import { and, button, capital, fold, link, many, or, origin, reasons, risk, sort, when } from "./parts.js";

const ENDED = { approve: "Approved", send_back: "Sent back", reject: "Rejected" };
const STATE = { in_review: ["Waiting for a signature", "tag wait"], scheduled: ["Signed, not published yet", "tag good"], published: ["Published", "tag good"], returned: ["Sent back", "tag bad"], rejected: ["Rejected", "tag bad"], discarded: ["Discarded", "tag"], open: ["Being written", "tag"] };
const FROM = { ai: "Written by the AI from documents", failure: "It came from a test that failed", report: "It came from a report", version: "It came from an earlier version" };
const PROOF = { sentence: ["With a source for it", "tag good"], piece: ["With the source of the whole piece", "tag"], none: ["Without a source", "tag bad"] };
const on = d => new Date(d).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
const NOTHING = "nothing", text = line => line.parts.join("");

/** "It is version 5.", or that of each piece */
function numbered({ versions, pieces }) {
  if (versions.length === 1) return `It is version ${versions[0].version}.`;
  const names = versions.slice(0, 3).map(v => `version ${v.version} of “${pieces.find(p => p.kind === v.kind && p.id === v.id)?.name ?? v.name ?? v.id}”`);
  return versions.length ? `It is ${and(names)}${versions.length > 3 ? `, and ${versions.length - 3} more` : ""}.` : "";
}

export async function show(box, desk, id) {
  if (!id) return void await desk.visit("/inbox");
  const { call, make, address, visit, say, alive, options } = desk, draft = Number(id);
  const top = make("div", "stack"), page = make("div", "stack wide"), head = make("div", "head");
  const trail = make("nav", "crumbs", link("Inbox", address("/inbox"))); trail.setAttribute("aria-label", "Where you are");
  let data = await call("review_get", { draft }), news = null, clash = null, before = null, note = { how: null, text: "" }, answer = null, next = null;
  const review = {};     // the review dates that this person chooses: {"kind/card": {place: day}}
  const solved = {};     // what this person says of each stop: {stop: true or false}

  const seen = d => new Set(d.pieces.flatMap(p => p.changes.flatMap(c => c.after.map(l => `${p.id} ${c.field} ${text(l)}`))));
  const about = q => q && JSON.stringify([q.kind, q.card, q.field, q.text, q.sources]);
  async function again() {
    const got = await call("review_get", { draft }); if (!alive()) return;
    if (about(got.question) !== about(data.question)) answer = null;      // it was about another sentence
    data = got; paint();
  }

  // ---- What changes, and what proves it
  /** The sentences of a side. Those with a number are the ones that need a proof; `fresh`: only what is new since this person opened it is marked */
  function side(name, lines, tag, word, numbers, fresh) {
    const list = make(numbers ? "ol" : "div", "sentences", ...lines.map(l => {
      const on = l.changed && (!fresh || fresh(l)), li = make(numbers ? "li" : "p", "said-text", ...l.parts.map((t, n) => n % 2 && on ? make(tag, "", t) : t));
      if (on) li.append(" ", make("span", `tag ${tag === "ins" ? "good" : "bad"}`, fresh ? "New since you opened it" : word));
      return li;
    }));
    return make("div", "", make("h4", "", name), lines.length ? list : make("p", "note", "Nothing"));
  }
  function changes(p) {
    const old = data.draft.state === "published", says = { new: "New", removed: "It is removed", changed: "Changed" }, was = before;
    return make("div", "stack", make("div", "row", make("h3", "", p.name), make("span", "tag", says[p.state]), make("span", "note", `${sort(p.kind)}, ${p.department}`), p.kind === "document" ? link("See them in Words and texts", address("/words/texts")) : link("See it in Content", address(`/content/${p.kind}/${encodeURIComponent(p.id)}`))), ...p.asked.map(x => make("p", "note", `${x}.`)),
      ...p.changes.map(c => {
        const fresh = was && (l => !was.has(`${p.id} ${c.field} ${text(l)}`)), sides = [...(p.state === "new" ? [] : [side(old ? "Before" : "Published now", c.before, "del", "Removed", false, was && (() => false))]),
          ...(p.state === "removed" ? [] : [side(old ? "After" : "Proposed", c.after, "ins", "Added", p.proof.some(x => x.field === c.field), fresh)])];
        return make("div", "stack tight", make("h4", "part", c.name), make("div", sides.length > 1 ? "versus" : "", ...sides));
      }));
  }
  const organised = () => data.steps.map(s => make("div", "notice", make("p", "", `${s.says} By ${s.by}.${s.unsure ? ` Nobody has said which half ${many(s.unsure, "test")} belong${s.unsure === 1 ? "s" : ""} to: they stay with the first.` : ""}`),
    ...(s.lost.length ? [fold(`${many(s.lost.length, "sentence")} not said any more`, make("ul", "", ...s.lost.map(x => make("li", "", `“${x.text}”, in ${x.where}`))))] : [])));      // moved, split or joined, before each piece
  const linked = () => data.broken.map(t => make("div", "notice bad", make("p", "", make("b", "", `“${t.a.name}” and “${t.b.name}” would no longer give the same figures. `), `${t.says} ${t.by} linked them to be warned of this.`), link("See the other one", address(`/content/article/${encodeURIComponent(t.b.id)}`), "button")));      // two articles that have to go on saying the same
  const several = () => data.pieces.length > 1;
  const named = (p, ...inside) => make("div", "stack", ...(several() ? [make("h3", "", p.name)] : []), ...inside);
  function proof(p) {
    if (p.kind === "document") return named(p, make("p", "", "Words and fixed texts state nothing that needs a proof."));
    if (p.state === "removed") return named(p, make("p", "", "It is removed: there is nothing to prove."));
    if (!p.proof.length) return named(p, make("p", "", "Its texts state nothing that needs a proof: names, descriptions and questions of customers."));
    return named(p, ...p.proof.map(part => make("div", "stack tight", make("h4", "part", part.name), make("ul", "rows", ...part.sentences.map(s => make("li", "stack tight",
      make("div", "row", make("b", "", `Sentence ${s.n}`), make("span", PROOF[s.proof][1], PROOF[s.proof][0]), ...(s.new ? [] : [make("span", "note", "Does not change")])), make("p", "said-text", s.text), ...(s.sources.length ? [make("div", "from", origin(s.sources))] : [])))))));
  }

  // ---- What the chat would answer, and whom it affects
  function simulated() {
    const t = data.test, inside = [];
    if (t.state === "none") inside.push(make("p", "", t.says));
    else {
      const s = t.said, places = [...new Set(s.answers.map(a => `${a.country}, ${a.language}`))], worst = s.answers.find(a => a.verdict === "worse") ?? s.answers[0], select = make("select"), shown = make("div", "stack");
      const one = a => make("div", "boxed stack tight", make("p", "", `“${a.asked}”`), make("div", "versus", ...[["Today", a.before], ["With the change", a.after]].map(([name, x]) => make("div", "", make("h4", "", name), make("p", "said-text", !x ? "Not asked." : x.error ? "The model failed." : x.text || "It says nothing.")))),
        ...(a.verdict ? [make("div", "row", make("span", `tag ${{ better: "good", worse: "bad" }[a.verdict] ?? ""}`, capital(a.verdict)), make("span", "note", `Said by a person who read both.${a.note ? ` “${a.note}”` : ""}`))] : [make("p", "note", "Nobody has said whether it is better.")]));
      const paintOne = () => shown.replaceChildren(...s.answers.filter(a => `${a.country}, ${a.language}` === select.value).map(one));
      inside.push(make("p", "", `Simulation. Of ${many(s.n, "test question")}, ${s.better + s.worse} ${s.better + s.worse === 1 ? "changes" : "change"} and ${s.worse} ${s.worse === 1 ? "gets" : "get"} worse.`));
      if (s.phrases.length) { const worse = fold(`${many(s.phrases.length, "phrase")} that no longer ${s.phrases.length === 1 ? "opens" : "open"} the right topic`, make("ul", "", ...s.phrases.map(p => make("li", "", `“${p.text}”, ${p.country}, ${p.language}: right ${p.before.right} of ${p.before.n} times today, ${p.after.right} of ${p.after.n} with the change`)))); worse.open = true; inside.push(worse); }
      if (t.losses) inside.push(make("div", "notice", make("p", "", t.accepted_loss ? `${t.accepted_by} accepts what gets worse: “${t.accepted_loss}”` : "Nobody has explained why what gets worse is accepted.")));
      if (places.length) { options(select, places.map(x => [x, x]), `${worst.country}, ${worst.language}`); select.onchange = paintOne; paintOne(); inside.push(make("label", "field narrow", "Country and language", select), shown); }
      else inside.push(make("p", "note", "The change does not touch any answer, so only which topic opens was tested."));
      inside.push(make("p", "note", `Asked to ${t.model}, ${when(t.at)}, against ${t.against}.`), make("p", "", link("See the whole test", address(`/drafts/${draft}`))));
    }
    return make("section", "panel", make("h2", "", "What the chat would answer"), ...inside, make("p", "note", "Not checked with real data: this company has no system for it."));
  }
  const whom = p => {
    if (p.kind === "document") return named(p, make("p", "", "The words and the fixed texts are the same in every country: they change for whoever reads that language."));
    const rows = p.countries.flatMap(c => [make("dt", "", c.name), make("dd", "", c.state === "changes" ? "Takes the change" : c.state === "gone" ? "It stops being offered" : c.state === "none" ? "Not offered"
      : c.own ? `Has its own ${c.own.figures.length ? `amount: ${and(c.own.figures)}` : `text: “${c.own.text}”`}.${c.own.who.length ? ` ${or(c.own.who)} decides.` : ""}` : "Does not change", ...(c.own ? [" ", link(`What ${c.name} says`, address(`/markets/${p.kind}/${encodeURIComponent(p.id)}`, { market: c.id }))] : []))]);
    return named(p, make("dl", "facts", ...rows));
  };

  // ---- The decision
  function decide() {
    const q = data.question, wrong = make("p", "wrong"), why = make("textarea"), label = make("span"), send = button("", () => go(note.how)), nope = make("p", "notice");
    const ask = make("div", "stack boxed", make("label", "field", label, why), make("div", "row", send, button("Cancel", () => { ask.hidden = true; note.how = null; from?.focus(); }, "plain")));
    let from = null, busy = false;
    why.rows = 3; why.maxLength = 2000; why.value = note.text; why.oninput = () => { note.text = why.value; }; wrong.setAttribute("role", "alert"); nope.setAttribute("aria-live", "polite");
    const reason = how => e => { note.how = how; from = e.currentTarget; open(); why.focus(); };
    const approve = button("Approve", () => go("approve")), back = button("Send back", reason("send_back")), reject = button("Reject", reason("reject"));
    const edit = data.edit ? button("Edit", () => visit(`/drafts/${draft}`, { edit: 1 })) : null;
    function open() { ask.hidden = !note.how; label.textContent = note.how === "reject" ? "Why it is rejected" : "What has to be put right"; send.textContent = note.how === "reject" ? "Reject it" : "Send it back"; }
    function allowed() {
      const lacks = q && answer === null, first = !!data.rules?.waits, unsaid = data.stops.some(s => s.asks && solved[s.id] === undefined) || dates.missing();
      approve.disabled = busy || lacks || first || unsaid || q && answer === NOTHING; back.disabled = reject.disabled = send.disabled = busy || lacks; if (edit) edit.disabled = busy;
      nope.hidden = !(q && answer === NOTHING); nope.textContent = nope.hidden ? "" : `You have said that nothing proves ${q.where}. Send it back or edit it.`;
    }
    async function go(decision) {
      const reason = decision === "approve" ? "" : note.text; busy = true; allowed(); wrong.textContent = "";
      try {
        const got = await call("review_decide", { draft, revision: data.draft.revision, decision, ...(reason ? { reason } : {}), ...(q ? { evidence: answer === NOTHING ? NOTHING : Number(answer) } : {}), ...(decision === "approve" ? { ...(data.stops.length ? { solves: solved } : {}), review_by: chosen(review) } : {}) });
        news = decision === "send_back" ? `Sent back: ${reason}` : decision === "reject" ? "Rejected." : got.release ? `Published. ${numbered(got)}${got.told.length ? ` ${and(got.told)} ${got.told.length === 1 ? "has" : "have"} been told.` : ""}` : `Signed by you. ${many(got.signers.filter(s => !s.signed).length, "more signature")} missing. It does not reach customers yet.`;
        data = got; clash = before = null; note = { how: null, text: "" }; next = (await call("inbox_list").catch(() => ({ sign: [] }))).sign[0] ?? null;
        if (!alive()) return;
        paint(); say(news); scrollTo(0, 0); (top.querySelector("a, button") ?? document.getElementById("f-main"))?.focus({ preventScroll: true });
      } catch (e) {
        busy = false; allowed(); wrong.textContent = e.message;
        if (e.status !== 409) return;
        const had = seen(data), was = data.draft.revision;
        try { clash = e.message; const fresh = await call("review_get", { draft }); if (!alive()) return; if (about(fresh.question) !== about(q)) answer = null; before = fresh.draft.revision !== was ? had : null; data = fresh; paint(); say(clash); scrollTo(0, 0); } catch { clash = null; /* what is on the page is still there, with the error */ }
      }
    }
    const inside = [], dates = chooser(data.review, review, allowed);
    if (q) {
      const choice = (value, ...what) => { const input = make("input"); input.type = "radio"; input.name = "proof"; input.value = value; input.checked = String(answer) === String(value); input.onchange = () => { answer = value; allowed(); }; return make("label", "check", input, make("span", "", ...what)); };
      inside.push(make("fieldset", "boxed", make("legend", "", `What proves ${q.where}?`), make("p", "quote", q.text), ...q.sources.map((x, n) => choice(n, x.where, ...(x.sentence ? [make("span", "note", ` It says: “${x.sentence}”`)] : x.proves ? [make("span", "note", ` It proves: ${x.proves}`)] : []))), choice(NOTHING, "Nothing sufficient"),
        make("p", "note", "Answer to be able to decide. The answer stays in the history.")), nope);
    }
    if (data.stops.some(s => s.asks)) inside.push(...solves(desk, data.stops, solved, allowed), make("p", "note", "Answer to be able to approve it."));
    inside.push(...dates.nodes);
    const others = data.if_edited;
    if (data.rules?.waits) inside.push(make("p", "notice", "To approve it, classify first the cases of the rule that changes."));
    inside.push(make("div", "row ways", approve, ...(edit ? [edit] : []), back, reject), ...(edit ? [make("p", "note", `If you edit, you become an author. ${others.length ? `When you finish, ${or(others)} will sign.` : "Nobody else can sign it then, so it could not be sent."}`)] : []), ask, wrong);
    open(); allowed();
    return make("section", "panel decide", make("h2", "", "Your decision"), ...inside);
  }
  function after() {
    const n = data.signers.length;
    return make("section", "panel", make("h2", "", "After your signature"), make("p", "", data.draft.on ? `${n === 1 ? "Your signature is enough." : `${n} different people have to sign.`} It is published on ${on(data.draft.on)}, when the day begins, in all countries at once.` : data.draft.together?.others.some(x => x.state !== "scheduled") ? "It is published when the others that go with it are signed too, all at once." : n === 1 ? "Your signature is enough: it is published at once." : `${n} different people have to sign. It is published with the last signature. You will see what the others say when you have decided.`), ...(n > 1 ? [signers(data.signers)] : []),
      ...(data.will_tell.length ? [make("p", "", "These people will be told:"), make("ul", "", ...data.will_tell.map(p => make("li", "", `${p.name}, ${p.of}`)))] : [make("p", "", "Nobody else has to be told.")]));
  }
  function decided() {
    const waits = data.draft.state === "in_review";
    return make("section", "panel", make("h2", "", "Signatures"), ...(data.versions.length ? [make("p", "", numbered(data)), make("ul", "links", ...data.versions.map(v => make("li", "", link(`Versions of ${v.name ?? data.pieces.find(p => p.kind === v.kind && p.id === v.id)?.name ?? v.id}`, address(`/versions/${v.kind}/${encodeURIComponent(v.id)}`)))))] : []), ...(waits ? [make("p", "", "It waits for:"), signers(data.signers)] : []),
      ...(data.decided.length ? [make("ul", "rows", ...data.decided.map(s => make("li", "stack tight", make("div", "row", make("span", "", `${ENDED[s.decision]} by ${s.by}`), ...(s.reason ? [make("span", "", `“${s.reason}”`)] : []), make("span", "note push", when(s.at))),
        ...(s.evidence ? [make("p", "note", `What proves “${s.evidence.text}”: ${s.evidence.answer ? s.evidence.answer.where : "nothing sufficient"}.`)] : []))))] : []),
      ...(data.told.length ? [make("p", "note", `${and(data.told)} ${data.told.length === 1 ? "was" : "were"} told.`)] : []));
  }

  function paint() {
    const { draft: d, request, pieces } = data, said = [];
    if (news) said.push(make("div", "notice good", make("p", "", news), next ? link("Review the next one", address(`/reviews/${next.id}`), "button") : link("Nothing else waits for you. Back to the inbox", address("/inbox"), "button")));
    if (clash) said.push(make("div", "notice bad", make("p", "", clash)));
    if (clash && !data.can && note.text) said.push(make("div", "stack boxed", make("h4", "", "Your notes"), make("p", "said-text", note.text)));
    if (request.stuck && d.state === "in_review") said.push(make("p", "notice bad", request.stuck));
    if (data.look) {
      const looked = button("I have looked at it", async () => { looked.disabled = true; try { await call("review_seen", { draft }); await again(); say("Noted."); } catch (e) { looked.disabled = false; say(e.message); } });
      said.push(make("div", "notice", make("p", "", "It was published with another person's signature, and it is yours too. If something is wrong, open the piece and propose another change."), looked));
    }
    if (d.state === "scheduled") said.push(make("p", "notice good", d.on ? `It is signed. It will be published on ${on(d.on)}, when the day begins, if everything still fits.` : "It is signed. It waits for the change that it is published with."));
    if (d.together) said.push(make("div", "notice", ...joined(d.together, address)));
    if (d.state === "returned" && request.stuck) said.push(make("p", "notice bad", `${d.on ? "It was not published on its day. " : ""}${request.stuck}`));
    if (["open", "discarded"].includes(d.state)) said.push(make("p", "notice", `${request.says ?? "It was changed."} It is not what somebody was asked to sign any more.${d.state === "open" ? " It comes back to the inbox when somebody asks for a signature again." : ""}`));
    if (data.unreviewed) said.push(make("p", "notice", "Nobody who reviews this language has written it or can sign it. If it is published, it is marked “Not reviewed by a native speaker”."));
    if (data.author && d.state === "in_review") said.push(make("p", "notice", "You have edited this draft, so somebody else signs it."));
    said.push(...data.stops.map(s => stopped(desk, s, true)));
    said.push(...data.again.map(rejected));
    top.replaceChildren(...said);
    page.replaceChildren(
      make("section", "panel", make("div", "row", risk(data.risk), make("span", "note", `Asked by ${request.by}, ${when(request.at)}`)), reasons(data.why, several()), make("p", "quote", request.reason), ...(data.raise.length ? [raise(desk, draft, data.raise, again)] : [])),
      make("section", "panel", make("h2", "", "What changes"), ...organised(), ...linked(), ...pieces.map(changes)),
      ...rules(desk, data.rules, draft, async answers => { const got = await call("review_classify", { draft, answers }); if (!alive()) return; data = got; paint(); }),
      make("section", "panel", make("h2", "", "What proves each sentence"), ...pieces.map(proof)),
      simulated(),
      forSigner(desk, data.check),
      make("section", "panel", make("h2", "", "Whom it affects"), ...pieces.map(whom)),
      ...(data.can ? [decide(), after()] : [decided()]));
    head.replaceChildren(make("div", "", make("h1", "", d.title), make("p", "row", make("span", STATE[d.state][1], STATE[d.state][0]), make("span", "note", `Draft, revision ${d.revision}. Proposed by ${and(d.authors) || "the AI"}.${FROM[data.origin] ? ` ${FROM[data.origin]}.` : ""}`))), link("Open the draft", address(`/drafts/${draft}`), "button"));
  }
  paint();
  box.append(make("div", "", trail, head), top, page);
}
