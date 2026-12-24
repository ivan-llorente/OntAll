// The home page, /: what this is, a published question with its answer in each country, and the way from a document to an answer, with the pages of each step.
// Without a company (nothing is loaded yet) it says how to begin. It never calls the model.
import { button, link, many } from "./parts.js";

export const front = true;     // the page goes from side to side, without margins

const STEPS = [     // the way of the knowledge, in its order. Each page is [address, what one does there]
  { name: "Bring what you know", what: "Documents as they are: PDF, Word, web pages, tables, emails. Your teams say how much each one weighs.",
    now: c => c.documents ? `${many(c.documents, "document")}${c.unweighed ? `, ${c.unweighed} waiting for a weight` : ""}` : "No documents yet",
    pages: [["sources", "Sources"]] },
  { name: "Turn it into signed content", what: "AI writes the drafts, each sentence with the passage that proves it. A person signs before customers see anything.",
    now: c => `${c.topics ? `${many(c.articles, "article")} in ${many(c.topics, "topic")}` : many(c.articles, "article")}. ${c.to_sign ? `${many(c.to_sign, "draft")} to sign` : c.drafts ? `${many(c.drafts, "open draft")}` : "No open drafts"}`,
    pages: [["content", "Content"], ["topics", "Topic map"], ["words", "Words and texts"], ["markets", "Countries"], ["inbox", "Inbox"], ["history", "History"]] },
  { name: "Answer customers", what: "The assistant answers and acts. What it cannot close reaches a person, with all that is known about it.",
    now: c => `${c.talks ? many(c.talks, "customer conversation") : "No customer conversations yet"}. ${c.cases ? many(c.cases, "open case") : "No open cases"}`,
    pages: [["bench", "Test bench"], ["chat", "Customer's chat"], ["cases", "Cases"], ["complaints", "Complaints"], ["shift", "The shift"], ["signatures", "Second signatures"]] },
  { name: "Find what fails", what: "Ask the same tests again after each change. Each failure says which part broke and what to change.",
    now: (c, last) => `${many(c.tests, "test")}. ${last ? `Last run: ${last.good} of ${last.done} passed` : "Not run yet"}`,
    pages: [["experiments", "Experiments"], ["quality", "What to fix"], ["conversations", "Conversations"]] }];
const VENDORS = [     // the providers of assistant/providers.py, [id, name, what to set where the server runs, what to know]
  ["anthropic", "Anthropic", ["export ANTHROPIC_API_KEY=..."]],
  ["openai", "OpenAI", ["export OPENAI_API_KEY=..."]],
  ["gemini", "Google Gemini", ["export GEMINI_API_KEY=..."]],
  ["mistral", "Mistral", ["export MISTRAL_API_KEY=..."]],
  ["bedrock", "Amazon Bedrock", ["export MODEL_PROVIDER=bedrock", "export AWS_REGION=...", "export AWS_PROFILE=..."], "It uses your AWS credentials, wherever you keep them, and any model that your account has with tools."],
  ["ollama", "Ollama, on your computer", ["export MODEL_ID=ollama/qwen3"], "No key, and nothing leaves your computer. Any model that you have pulled and that takes tools."],
  ["compatible", "Another one", ["export MODEL_PROVIDER=compatible", "export MODEL_URL=https://.../v1", "export MODEL_KEY=...", "export MODEL_ID=..."], "Any service that speaks as OpenAI's Chat Completions: OpenRouter, Groq, vLLM, LM Studio..."]];
const RULES = [["policies", "Policies"], ["autonomy", "Autonomy"], ["access", "Access"], ["settings", "Settings"]];

export async function show(box, desk) {
  const { make, address, company } = desk, found = company ? await desk.call("overview") : null, model = company ? (await desk.info()).model : null;
  const open = company && new Set(["bench", "chat", ...desk.menu.flatMap(g => g.pages.map(p => p.id))]);     // what this person may open

  const doors = company ? [link("Talk to it as a customer", address("/bench"), "button main"), link("See how it works", address("/how-it-works"), "button")] : [link("See how it works", "/how-it-works", "button")];
  const hero = make("section", "hero",
    make("div", "pitch", make("h1", "", "Turn what your company knows into an assistant that answers and acts"),
      make("p", "", "OntAll makes assistants built on your ontology and knowledge graph. Put in your documents: AI puts them in order and links them, your people sign them, and the assistant answers and acts with them. Before anything is done, code checks it against your rules. Customer support is the first use."),
      make("div", "row", ...doors)),
    !company ? begin(desk) : found.examples.length ? example(desk, found.examples) : make("div", "sheet", make("h2", "", "Customers get no answers yet"), make("p", "", found.counts.drafts + found.counts.to_sign ? "What is written is still in drafts. Somebody has to sign it." : "Write the first article, or bring your documents."), ...(open.has("content") ? [link("Open the content", address("/content"), "button")] : [])));

  const pages = all => make("ul", "links", ...all.filter(([id]) => open?.has(id)).map(([id, name]) => make("li", "", link(name, address(`/${id}`)))));
  const title = make("h2", "", "From a document to an answer"), way = make("ol", "way", ...STEPS.map(s => make("li", "",
    make("h3", "", s.name), make("p", "", s.what), ...(company ? [make("p", "now", s.now(found.counts, found.last)), pages(s.pages)] : []))));
  const c = found?.counts, rules = make("div", "rules", make("h3", "", "Your rules hold at every step"),
    make("p", "", c?.actions ? `${many(c.policies, "rule")} and ${many(c.actions, "action")} now. Before an action runs, code checks the rules that it has, and the model cannot skip it.` : "Code checks them before any action. The model cannot skip it."), ...(company ? [pages(RULES)] : []));
  box.append(hero,
    ...(model && !model.ready ? [vendors(desk, model)] : []),
    make("section", "", title, way, rules),
    ...(model?.ready ? [vendors(desk, model)] : []),
    ...(company ? [make("section", "yours", make("div", "", make("h2", "", "Try it with your own documents"), make("p", "", `${desk.companyName} can stay: yours is another company, and you change from one to the other in the header. Nothing reaches customers until somebody signs it.`)), bring(desk))] : []));
}

/** Whose model answers: any of them, and how to choose it. `model` is the one that the server has now; without it, nothing is loaded yet */
function vendors(desk, model) {
  const { make, say } = desk, tabs = make("div", "tabs"), how = make("div", "stack");
  const pick = id => {
    const [, name, lines, note] = VENDORS.find(v => v[0] === id);
    [...tabs.children].forEach((b, i) => b.setAttribute("aria-pressed", VENDORS[i][0] === id));
    how.replaceChildren(...lines.map(x => command(desk, x)), ...(note ? [make("p", "note", note)] : []));
    return name;
  };
  tabs.append(...VENDORS.map(([id, name]) => button(name, () => say(`${pick(id)}: how to use it`))));
  tabs.setAttribute("role", "group"); tabs.setAttribute("aria-label", "Vendor");
  pick(model?.provider ?? "anthropic");
  const now = model?.ready ? `Now it answers with ${model.model}. To change, set another one and start the server again.` : "Pick one, set it in the terminal of the server and start it again: the chat begins to answer. The rest of the pages already work.";
  return make("section", "yours", make("div", "", make("h2", "", "Use the vendor you prefer"), make("p", "", "Your content, your rules and your tests are the same with any of them. Compare several in the experiments and keep the one that answers your customers best."), make("p", "", now)), make("div", "stack", tabs, how));
}

/** A command to copy */
function command({ make, say }, text) {
  const copy = button("Copy", async () => { try { await navigator.clipboard.writeText(text); copy.textContent = "Copied"; say("Copied"); setTimeout(() => { copy.textContent = "Copy"; }, 2000); } catch { getSelection().selectAllChildren(code); } });
  const code = make("code", "", text); copy.setAttribute("aria-label", `Copy: ${text}`);
  return make("div", "command", code, copy);
}
const bring = desk => desk.make("div", "stack", command(desk, "uv run python bring.py my-company ~/docs"),
  desk.make("p", "note", "A folder, a file or a Git repository, with any structure or none. It proposes the ontology, writes the drafts and writes the tests. It calls the model of the vendor you prefer, and that vendor charges for it."));

function begin(desk) {     // nothing is loaded
  const { make } = desk;
  return make("div", "sheet", make("h2", "", "Nothing is loaded yet"), make("p", "", "Run one of these in the folder of the project, in another terminal."),
    make("h3", "", "Look around with an invented company"), command(desk, "uv run python load.py"), make("p", "note", "A bank in six countries and a small shop. No key, and it takes a few seconds."),
    make("h3", "", "Begin with your own documents"), bring(desk), make("p", "note", `Use the vendor you prefer: ${VENDORS.slice(0, -1).map(v => v[1]).join(", ")}, or any service compatible with OpenAI. The README says what to set for each one.`),
    make("div", "", button("Look again", desk.begin, "main")));
}

function example({ make, say }, all) {     // one question, and its answer as it is published in each country
  const title = make("h2", "", all.some(x => new Set(x.answers.map(a => a.text)).size > 1) ? "One question, the answer of each country" : "What customers ask, and what it answers"), pick = make("div", "asks"), where = make("div", "tabs"), answer = make("p", "answer"), who = make("ul", "trace"), body = make("div", "stack");
  let now = all[0], market = now.answers[0].market;
  const day = text => new Date(text).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  const step = (by, name, text) => make("li", "", make("span", `by by-${by}`, name), make("div", "", make("p", "", text)));
  const press = (box, n) => [...box.children].forEach((b, i) => b.setAttribute("aria-pressed", i === n));

  function paint(before) {     // `before`: the answer that was there. The words that it did not have are marked for a moment
    const a = now.answers.find(x => x.market === market) ?? now.answers[0], had = before && new Set(before.split(/\s+/)), same = new Set(now.answers.map(x => x.text)).size === 1;
    market = a.market;
    const runs = [];     // [whether it is new, text]
    for (const w of a.text.split(/(?<=\s)/)) { const fresh = !!had && !had.has(w.trim()); runs.at(-1)?.[0] === fresh ? runs.at(-1)[1] += w : runs.push([fresh, w]); }
    answer.replaceChildren(...runs.flatMap(([fresh, t]) => fresh ? [make("mark", "", t.trimEnd()), t.slice(t.trimEnd().length)] : [t]));
    who.replaceChildren(step("model", "Model", `Opens the topic “${now.topic}” and answers in the customer's language`),
      step("code", "Code", same ? "Gives it only what is published" : `Gives it only what applies in ${a.name}`), ...(now.reviewed ? [step("person", "Person", `Reviewed this text on ${day(now.reviewed)}`)] : []));
    press(where, now.answers.indexOf(a)); press(pick, all.indexOf(now));
    return a;
  }
  const text = () => (now.answers.find(x => x.market === market) ?? now.answers[0]).text;
  function countries() {
    where.hidden = now.answers.length < 2;
    where.replaceChildren(...now.answers.map(x => button(x.name, () => { const before = text(); market = x.market; paint(before); say(`${x.name}: ${x.text}`); })));
  }
  pick.append(...all.map(x => button(x.question, () => { now = x; countries(); const a = paint(); say(`${a.name}: ${a.text}`); })));
  pick.setAttribute("role", "group"); pick.setAttribute("aria-label", "Question"); where.setAttribute("role", "group"); where.setAttribute("aria-label", "Country");
  countries(); paint();
  body.append(where, answer);
  return make("div", "sheet", title, pick, body, who, make("p", "note small", "This is the published text, not a reply of the model."));
}
