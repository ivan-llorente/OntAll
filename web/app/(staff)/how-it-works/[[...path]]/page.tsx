import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Fragment } from "react";
import { addressIn, find, pathOf, text } from "@/lib/docs";
import { parse } from "@/lib/markdown";
import { Markdown } from "@/parts/markdown";
import { To } from "@/parts/to";
import { OnThisPage, SavedTour } from "./here";

const COVERS = { code: "Files", tests: "Tests", calls: "Calls", tables: "Tables", permissions: "Permissions", settings: "Settings", kinds: "Kinds of piece", commands: "Commands", variables: "Environment variables", jobs: "Work in the background" };
const OWN: Record<string, string> = { home: "/overview", "how-it-works": "" };      // where a page of the web is, if it is not at its name
type Props = PageProps<"/how-it-works/[[...path]]">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const path = pathOf((await params).path), title = (await find(path)).page?.title;
  return { title: path === "start" ? { absolute: "How it works, OntAll" } : title };
}

/** A page of the documentation, painted here from its Markdown */
export default async function Page({ params }: Props) {
  const path = pathOf((await params).path), { page, section, group } = await find(path);
  if (!page) notFound();
  const screen = path.startsWith("screens/") ? path.slice(8) : null, own = screen === null ? "" : OWN[screen] ?? `/${screen}`;
  const blocks = page.pending ? [] : parse(await text(path), path, addressIn), headings = (page.headings ?? []).filter(h => blocks.some(b => b.kind === "h2" && b.id === h.id));
  const covers = Object.entries(COVERS).filter(([key]) => page.covers?.[key]);
  return <main className="page" id="f-main" tabIndex={-1}>
    {path === "start" && <SavedTour />}
    <header className="cover">
      {section && <p className="where"><To href="/how-it-works">How it works</To><span>{section.name}</span><span>{group}</span></p>}
      <h1>{page.title}</h1>
      {page.summary && <p className="lead">{page.summary}</p>}
      {own && (own === "/chat" ? <a className="button" href="/chat">Open this page</a> : <To className="button" href={own}>Open this page</To>)}
    </header>
    <div className="reading">
      <article className="doc">
        {page.pending && <><p className="notice">This page is not written yet.</p>{!!page.features?.length && <><h2>What it will explain</h2><ul>{page.features.map(x => <li key={x}>{x}</li>)}</ul></>}</>}
        <Markdown blocks={blocks} />
        {!!covers.length && <><h3>What this page covers</h3><dl className="facts">{covers.map(([key, name]) => <Fragment key={key}><dt>{name}</dt><dd>{page.covers![key].map((x, n) => <Fragment key={x}>{n > 0 && ", "}<code>{x}</code></Fragment>)}</dd></Fragment>)}</dl></>}
      </article>
      {headings.length > 1 && <OnThisPage key={path} all={headings} />}
    </div>
  </main>;
}
