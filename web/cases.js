// What the chat passed to a person: /cases/<case>, and the assistant that helps whoever attends it. The cases are at the side.
import { make } from "./frame.js";
import { again, talk } from "./talk.js";
import { button, capital, data, fold, link, words } from "./parts.js";

const NOBODY = "Not identified";
const whose = c => !c.customer ? NOBODY : c.verification === "none" ? `${c.customer} (${NOBODY.toLowerCase()})` : c.customer;     // somebody else may be writing in a customer's session
const spoken = new Intl.DisplayNames("en", { type: "language" });
const tags = c => c.complaint && !c.complaint.somebody_reads_its_language ? [make("span", "tag wait", "No reader for this language")] : [];
/** In which language the customer wants to go on, if it had to be asked */
const writes = c => !Array.isArray(c.human_language) ? spoken.of(c.human_language) : !c.language_chosen ? "Not chosen yet" : c.language_chosen === "translation" ? `${spoken.of(c.customer_language)}, with automatic translation` : spoken.of(c.language_chosen);
export let fill = true;
let now = null;
export const shown = () => now?.shown();

export async function show(box, desk, id) {
  const { address, visit, options } = desk, [{ agents, model }, cases] = await Promise.all([desk.info(), desk.api("cases")]);
  const all = Object.entries(cases), key = id ?? all[0]?.[0], c = cases[key], asked = new URLSearchParams(location.search).get("agent"), agent = asked in agents ? asked : Object.keys(agents)[0];
  fill = !!c; now = null;
  if (!c) {
    const chat = link("Open the test bench", address("/bench"), "button main");
    if (all.length) desk.side("Cases", [side()], true);
    box.append(make("div", "head", make("h1", "", "Cases")), make("div", "empty",
      make("h2", "", id ? "There is no such case" : "There are no cases yet"),
      make("p", "", id ? "It may have been deleted when the data was reset." : "A case appears here when the chat passes a customer to a person, for example after asking to cancel a deposit."), ...(all.length ? [] : [chat])));
    return;
  }
  function side() {
    const list = make("ul", "list", ...all.map(([k, x]) => {
      const a = link(make("span", "", `${capital(words(x.department))}, ${whose(x)}`), address(`/cases/${encodeURIComponent(k)}`, { agent: asked }), "case");
      a.append(make("span", "note small", x.original_words || x.summary_en), ...(x.escalation?.urgent ? [make("span", "tag bad", "Urgent")] : []), ...(x.complaint ? [make("span", "tag", `Complaint ${x.complaint.number}`)] : []), ...tags(x));
      if (k === key) a.setAttribute("aria-current", "page");
      return make("li", "", a);
    }));
    const nav = make("nav", "stack", make("h2", "", "Cases from the chat"), list); nav.setAttribute("aria-label", "Cases");
    return nav;
  }
  if (!id) desk.move(`/cases/${encodeURIComponent(key)}`, { agent: asked });
  desk.side(`Case: ${capital(words(c.department))}, ${whose(c)}`, [side()]);

  const select = make("select"), name = `case/${key}/${agent}`, path = `/cases/${encodeURIComponent(key)}`;
  options(select, Object.entries(agents).map(([k, x]) => [k, `${x.team}, ${x.market}${x.person ? `, ${x.person}` : ""}`]), agent);
  select.onchange = () => visit(path, { agent: select.value });
  now = talk(name, desk, { begin: () => ({ agent, case: key }), model, human: true, ideas: ["What should I do first?", "Write the reply for the customer"], hello: "Ask about the case, or pick an example.",
    inside: [fold("What the agent receives", data({ ...c, customer: whose(c), market: c.market ?? "They have not said the country" }))] });
  now.node.querySelector(".fold").open = true;
  const mine = now, fresh = button("New conversation", () => { if (mine.busy) return desk.say("Wait until the assistant has answered."); again(name, desk); visit(path, { agent: asked }); });
  box.append(make("div", "head", make("div", "", make("h1", "", `${capital(words(c.department))} case, ${whose(c)}`), make("p", "note", c.customer_note || c.original_words ? `“${c.customer_note || c.original_words}”` : c.summary_en),
      make("div", "row", make("span", "note", `Number ${c.complaint?.number ?? key.slice(0, 6).toUpperCase()}. Language to write in: ${writes(c)}.`), ...tags(c))),
    make("div", "row", make("label", "row", "Acting as agent ", select), fresh)), now.node);
}
