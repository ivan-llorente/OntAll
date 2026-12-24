"use client";
// What the pages of the sources share: what each weight means, how a source stands, and a passage as its document says it.
// What a document says is shown as text and nothing else.
import { Fragment, type ReactNode } from "react";
import { and } from "@/lib/words";
import { Crumbs, Facts, Fold } from "@/parts/parts";
import { To } from "@/parts/to";

export type Weight = "rules" | "helps" | "signal";
export const WEIGHTS: Record<Weight, [string, string]> = { rules: ["Rules", "It wins if there is a clash. Terms, prices, regulations."], helps: ["Helps", "It explains, but sets no prices or requirements."],
  signal: ["Signal only", "It points out that something is missing. It proves nothing. Conversations, tickets, notes."] };
const STANDING = { in_use: ["In use", "tag good"], waiting: ["Waiting for its weight", "tag wait"], expired: ["No longer valid", "tag"], future: ["Not valid yet", "tag wait"], replaced: ["Replaced by another", "tag"], stopped: ["Not used any more", "tag bad"] };
export type Standing = keyof typeof STANDING;
export type Where = { page?: number; sheet?: string; minute?: string; author?: string; at?: string; quoted?: boolean; row?: number; paragraph?: number; line?: number; section?: string };
export type Cells = [string, string][];
export type Passage = { position: number; kind: string; text: string; cells?: Cells; notes: number[]; language?: string; place: Where };

export const day = (d: string) => new Date(d).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", ...(d.length === 10 ? { timeZone: "UTC" } : {}) });
export const where = (markets: string[]) => markets.length ? and(markets) : "All countries";
export const review = (topic: string) => `/sources/review/${encodeURIComponent(topic)}`;

export const Trail = ({ children }: { children?: ReactNode }) => <Crumbs><To href="/sources">Sources</To>{children}</Crumbs>;
export const Stands = ({ now }: { now: Standing }) => <span className={STANDING[now][1]}>{STANDING[now][0]}</span>;
export const Meanings = () => <section className="panel"><h2>What each weight means</h2><Facts rows={Object.values(WEIGHTS)} /></section>;
/** Figures of a page, the first one bigger */
export const Figures = ({ all }: { all: [number, string][] }) => <dl className="metrics">{all.map(([n, text], i) => <div key={text} className={i ? "" : "first"}><dt>{text}</dt><dd>{n.toLocaleString("en-GB")}</dd></div>)}</dl>;

/** Where a passage is in its document, in words */
export const placed = (x: Where) => [x.page && `Page ${x.page}`, x.sheet && `Sheet ${x.sheet}`, x.minute && `Minute ${x.minute}`, x.author, x.at, x.quoted && "Quoted from an earlier message", x.row && `Row ${x.row}`, x.paragraph && `Paragraph ${x.paragraph}`, x.line && !x.minute && `Line ${x.line}`].filter(Boolean).join(" · ") || "At the beginning";
/** A row of a table, with the heading of each cell */
export const Row = ({ cells }: { cells: Cells }) => <Facts rows={cells.map(([h, v]) => [h || "No heading", v || <span className="note">Empty</span>])} />;

/** `notes`: what each note at the foot says, by its place. `language`: that of the document */
export const Passages = ({ all, notes, language }: { all: Passage[]; notes: Record<number, string>; language?: string }) => <ol className="passages">{all.map(p => <li key={p.position}>
  <div className="note small"><span>{placed(p.place)}</span>{p.kind === "note" && <div>Note</div>}{p.language && language && p.language !== language && <div>Language: {p.language}</div>}</div>
  <div className="stack tight">{p.cells ? <Row cells={p.cells} /> : <p className={`said-text${p.kind === "heading" ? " strong" : ""}`}>{p.text}</p>}
    {p.notes.map(n => <p key={n} className="note said-text"><span className="only-read">It calls this note: </span>{notes[n] ?? `Note in passage ${n}`}</p>)}</div></li>)}</ol>;

/** What could not be read of a document, and what whoever read it says */
export const Unread = ({ r }: { r: { unread?: number[]; notices?: string[] } }) => <>{!!r.unread?.length && <div className="notice"><p>{r.unread.length === 1 ? `Page ${r.unread[0]} has no text. It may be an image.` : `Pages ${and(r.unread.map(String))} have no text. They may be images.`}</p></div>}
  {!!r.notices?.length && <ul className="note">{r.notices.map(x => <li key={x}>{x}</li>)}</ul>}</>;

export type Compared = { with: number; same: number; changed: number; new: number; removed: number; first: { changed: [Passage, Passage][]; new: Passage[]; removed: Passage[] } };
/** What is different from the version before */
export function Changes({ c }: { c: Compared }) {
  const more = (n: number, all: unknown[]) => n > all.length && <p className="note">And {n - all.length} more.</p>, side = (name: string, p: Passage) => <div><h3>{name} · {placed(p.place)}</h3><p className="said-text">{p.text}</p></div>;
  return <section className="panel"><h2>{c.changed + c.new + c.removed ? `Compared with version ${c.with}: ${c.changed} of ${c.same + c.changed + c.new} passages changed, ${c.new} new and ${c.removed} removed` : `It says the same as version ${c.with}`}</h2>
    {!!c.changed && <div className="stack">{c.first.changed.map(([a, b], n) => <div key={n} className="versus">{side("Before", a)}{side("Now", b)}</div>)}{more(c.changed, c.first.changed)}</div>}
    {(["new", "removed"] as const).map(k => !!c[k] && <Fragment key={k}><Fold title={`${k === "new" ? "New" : "Removed"} (${c[k]})`}><ul className="rows">{c.first[k].map((p, n) => <li key={n}><div className="note small">{placed(p.place)}</div><p className="said-text">{p.text}</p></li>)}</ul>{more(c[k], c.first[k])}</Fold></Fragment>)}</section>;
}
