"use client";
// The front of OntAll Assistant, /assistant: what it does, a published question with its answer in each country, and the way from a document to an answer, with the pages of each step.
// Without a company (nothing is loaded yet) it says how to begin. It never calls the model.
import Link from "next/link";
import { type ReactNode, useState } from "react";
import { useFrame } from "@/frame/frame";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { many } from "@/lib/words";
import { Begin, Bring, Vendors } from "@/parts/begin";
import { Choices, Step } from "@/parts/parts";

type Answer = { market: string; name: string; text: string };
type Question = { question: string; topic: string; reviewed?: string; answers: Answer[] };
type Counts = Record<"documents" | "unweighed" | "topics" | "articles" | "to_sign" | "drafts" | "talks" | "cases" | "tests" | "policies" | "actions", number>;
type Overview = { counts: Counts; last?: { good: number; done: number }; examples: Question[] };

const STEPS: { name: string; what: string; now: (c: Counts, last?: Overview["last"]) => string; pages: [string, string][] }[] = [     // the way of the knowledge, in its order. Each page is [address, what one does there]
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
const RULES: [string, string][] = [["policies", "Policies"], ["autonomy", "Autonomy"], ["access", "Access"], ["settings", "Settings"]];

export default function Assistant() {
  return <Screen name="assistant" kind="front" empty={<><Hero doors={<Link className="button" href="/how-it-works">See how it works</Link>}><Begin /></Hero><Way /></>}
    load={async desk => ({ found: await desk.call<Overview>("overview"), model: (await desk.info()).model })}>{(desk, { found, model }) => {
      const open = new Set(["bench", "chat", ...desk.menu.flatMap(g => g.pages.map(p => p.id))]), vendors = <Vendors key="vendors" model={model} />;     // what this person may open
      return <>
        <Hero doors={<><Link className="button main" href={desk.address("/bench")} prefetch={false}>Talk to it as a customer</Link><Link className="button" href={desk.address("/how-it-works")} prefetch={false}>See how it works</Link></>}>
          {found.examples.length ? <Example all={found.examples} /> : <div className="sheet">
            <h2>Customers get no answers yet</h2>
            <p>{found.counts.drafts + found.counts.to_sign ? "What is written is still in drafts. Somebody has to sign it." : "Write the first article, or bring your documents."}</p>
            {open.has("content") && <Link className="button" href={desk.address("/content")} prefetch={false}>Open the content</Link>}
          </div>}
        </Hero>
        {!model.ready && vendors}
        <Way desk={desk} open={open} found={found} />
        {model.ready && vendors}
        <section className="yours">
          <div><h2>Try it with your own documents</h2><p>{desk.companyName} can stay: yours is another company, and you change from one to the other in the header. Nothing reaches customers until somebody signs it.</p></div>
          <Bring />
        </section>
      </>;
    }}</Screen>;
}

const Hero = ({ doors, children }: { doors: ReactNode; children: ReactNode }) => <section className="hero">
  <div className="pitch">
    <h1>Turn what your company knows into an assistant that answers and acts</h1>
    <p>OntAll Assistant makes assistants built on your ontology and knowledge graph. Put in your documents: AI puts them in order and links them, your people sign them, and the assistant answers and acts with them. Before anything is done, code checks it against your rules. Customer support is the first use.</p>
    <div className="row">{doors}</div>
  </div>
  {children}
</section>;

function Way({ desk, open, found }: { desk?: Desk; open?: Set<string>; found?: Overview }) {
  const c = found?.counts;
  const pages = (all: [string, string][]) => desk && <ul className="links">{all.filter(([id]) => open!.has(id)).map(([id, name]) => <li key={id}>{id === "chat" ? <a href={desk.address("/chat")}>{name}</a> : <Link href={desk.address(`/${id}`)} prefetch={false}>{name}</Link>}</li>)}</ul>;
  return <section>
    <h2>From a document to an answer</h2>
    <ol className="way">{STEPS.map(s => <li key={s.name}><h3>{s.name}</h3><p>{s.what}</p>{c && <p className="now">{s.now(c, found.last)}</p>}{pages(s.pages)}</li>)}</ol>
    <div className="rules">
      <h3>Your rules hold at every step</h3>
      <p>{c?.actions ? `${many(c.policies, "rule")} and ${many(c.actions, "action")} now. Before an action runs, code checks the rules that it has, and the model cannot skip it.` : "Code checks them before any action. The model cannot skip it."}</p>
      {pages(RULES)}
    </div>
  </section>;
}

function Example({ all }: { all: Question[] }) {     // one question, and its answer as it is published in each country
  const { say } = useFrame(), [now, setNow] = useState(all[0]), [market, setMarket] = useState(all[0].answers[0].market), [before, setBefore] = useState<string | null>(null);
  const of = (q: Question, m: string) => q.answers.find(a => a.market === m) ?? q.answers[0], a = of(now, market), several = (q: Question) => new Set(q.answers.map(x => x.text)).size > 1;
  const had = before !== null && new Set(before.split(/\s+/));     // the words that the answer before did not have are marked for a moment
  const day = (text: string) => new Date(text).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  const tell = (x: Answer) => say(`${x.name}: ${x.text}`);
  return <div className="sheet">
    <h2>{all.some(several) ? "One question, the answer of each country" : "What customers ask, and what it answers"}</h2>
    <Choices cls="asks" label="Question" all={all.map(q => [q, q.question])} now={now} pick={q => { setNow(q); setBefore(null); setMarket(of(q, market).market); tell(of(q, market)); }} />
    <div className="stack">
      {now.answers.length > 1 && <Choices label="Country" all={now.answers.map(x => [x.market, x.name])} now={a.market} pick={m => { setBefore(a.text); setMarket(m); tell(of(now, m)); }} />}
      <p className="answer" key={`${now.question} ${a.market}`}>{a.text.split(/(?<=\s)/).map((w, n) => had && !had.has(w.trim()) ? <mark key={n}>{w}</mark> : w)}</p>
    </div>
    <ul className="trace">
      <Step by="model">Opens the topic “{now.topic}” and answers in the customer&apos;s language</Step>
      <Step by="code">{several(now) ? `Gives it only what applies in ${a.name}` : "Gives it only what is published"}</Step>
      {now.reviewed && <Step by="person">Reviewed this text on {day(now.reviewed)}</Step>}
    </ul>
    <p className="note small">This is the published text, not a reply of the model.</p>
  </div>;
}
