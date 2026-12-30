"use client";
// The home page of the portal, /: one rule of a company, and what each of the two products does with it. Below, what they share and who decides.
// The example is of an invented company, and the program works out from its cards what each product would do. It never calls the model.
import "@fontsource-variable/instrument-sans/index.css";
import Link from "next/link";
import { type ReactNode, useState } from "react";
import { useFrame } from "@/frame/frame";
import { Screen } from "@/frame/screen";
import type { Desk } from "@/lib/desk";
import { Begin } from "@/parts/begin";
import { Choices } from "@/parts/parts";

type Country = { id: string; name: string; says: string; holds: boolean; answer: string; way: { name: string; actor: "person" | "code" }[]; stopped: { name: string; says: string } | null };
type Example = { asks: string; flow: string; countries: Country[] };
type Portal = { /** Of this company or, if it has none, of another one that has */ flows: { company: string; name: string; rule: Example | null } | null; waiting: { page: string; name: string; n: number }[] };

const SHARED: [string, string][] = [
  ["The ontology", "What there is in your company and how it is linked: customers, cards, loans."],
  ["The rules", "What must always be so, with what each country says of its own."],
  ["The people", "Who may do, sign or see something, in which team and country."],
  ["The connectors", "The systems that you already have, which do the payments and keep the data. Here they are simulated."]];
const DECIDE: [string, string][] = [
  ["The model reads and proposes", "It understands what a customer writes or what an email asks for. It never says whether something may be done."],
  ["Code decides", "It checks every action against your rules just before it runs, with the data of that moment."],
  ["People approve", "What is delicate waits for whoever may do it, and for a second signature if you say so."]];

export default function Home() {
  return <Screen name="home" kind="front" empty={<div className="portal"><Open /><section className="begin"><Begin /></section><Rest /></div>} load={desk => desk.call<Portal>("portal")}>{(desk, found) => {
    const flows = (path: string) => found.flows ? `${path}?company=${found.flows.company}` : desk.address(path);      // to a company that has them
    return <div className="portal">
      <Open>{found.waiting.some(w => w.n) && <Waiting desk={desk} all={found.waiting.filter(w => w.n)} />}</Open>
      <Two desk={desk} flows={flows} company={found.flows?.name} example={found.flows?.rule ?? null} />
      <Rest services={flows("/backends")} />
    </div>;
  }}</Screen>;
}

const Open = ({ children }: { children?: ReactNode }) => <section className="opening">
  <h1><span>Write your rules once. </span><span>Let the work follow them.</span></h1>
  <p>OntAll keeps how your company works in one place. One product answers your customers with it. The other carries the work of operations to its end.</p>
  {children}
</section>;

/** For whoever chose who they are inside a product */
const Waiting = ({ desk, all }: { desk: Desk; all: Portal["waiting"] }) => <p className="waits-now">{desk.me?.name}, in {desk.companyName}: {all.map((w, n) => <span key={w.page}>{n > 0 && ", "}<Link href={desk.address(`/${w.page}`)} prefetch={false}>{w.n} {w.name.toLowerCase()}</Link></span>)} {all.length === 1 && all[0].n === 1 ? "waits" : "wait"} for you.</p>;

/** From the rule to each product. A light goes down both at once, because the same rule reaches the two */
const WAYS = ["M560 0C560 104 280 64 280 168", "M560 0C560 104 840 64 840 168"];

/** The logo made large: a rule, and the two products that hang from it. Another country changes the rule, and with it what both do */
function Two({ desk, flows, company, example }: { desk: Desk; flows: (path: string) => string; company?: string; example: Example | null }) {
  const { say } = useFrame(), [now, setNow] = useState(example?.countries[0] ?? null);
  return <section className="tree" aria-label="The two products">
    {now && example && <div className="root">
      <p className="the-rule">{now.says.split(/(\d+)/).map((part, n) => n % 2 ? <span key={part} className="figure">{part}</span> : part)}</p>
      {example.countries.length > 1 && <Choices label="Country" all={example.countries.map(c => [c, c.name])} now={now} pick={c => { setNow(c); say(`${c.name}: ${c.says}`); }} />}
    </div>}
    {now && <svg key={now.id} className="ties" viewBox="0 0 1120 168" aria-hidden="true">{WAYS.map(d => <path key={d} d={d} />)}{WAYS.map(d => <path key={d} className="light" pathLength="100" d={d} />)}</svg>}
    <article key={`ring ${now?.id}`} className="ring">
      <h2>OntAll Assistant</h2>
      <p className="what">Your customers write in a chat. It answers with what your people have signed, and does what they ask for if the rules let it.</p>
      {now && example && <div className="shown"><p className="msg me">{example.asks}</p><p className="msg">{now.answer}</p></div>}
      <div className="row"><Link className="button main" href={desk.address("/assistant")} prefetch={false}>Open OntAll Assistant</Link></div>
    </article>
    <article key={`dot ${now?.id}`} className="dot">
      <h2>OntAll Flows</h2>
      <p className="what">Somebody of the team starts a case, an email arrives, or it is the day. It goes on by itself until it needs a person, and checks who the customer is when a step asks for it.</p>
      {now && example && <ol className="shown along">
        <li>The team starts a case about the same thing</li>
        {now.way.map(s => <li key={s.name} className={s.actor}>{s.name}<small>{s.actor === "person" ? "A person" : "By itself"}</small></li>)}
        {now.stopped && <li className="stopped">{now.stopped.name}: not allowed<small>{now.stopped.says.split(". ")[0]}. The team is told.</small></li>}
      </ol>}
      <div className="row"><Link className="button main" href={flows("/flows")} prefetch={false}>Open OntAll Flows</Link><Link href={flows("/processes")} prefetch={false}>See the processes</Link></div>
    </article>
    {company && now && <p className="note small from-whom">{company} is an invented company. What each product does here is worked out from its rules.</p>}
  </section>;
}

const Rest = ({ services }: { services?: string }) => <>
  <section className="shared">
    <div>
      <h2>Both start from the same place</h2>
      <p>Your people write it, your documents bring it, and a backend service can too, with what its team writes down while it builds it.</p>
      {services && <p><Link href={services} prefetch={false}>See the backend services</Link></p>}
    </div>
    <dl>{SHARED.map(([name, says]) => <div key={name}><dt>{name}</dt><dd>{says}</dd></div>)}</dl>
  </section>
  <section className="decide-who">
    {DECIDE.map(([name, says]) => <div key={name}><h2>{name}</h2><p>{says}</p></div>)}
  </section>
</>;
