"use client";
// What the pages of words and fixed texts share: their tabs, how a text is shown with its blanks, and what is known of it in each language.
import type { ReactNode } from "react";
import type { Desk } from "@/lib/desk";
import { Crumbs } from "@/parts/parts";
import { To } from "@/parts/to";

export type Known = { state: "original" | "ai" | "changed" | "reviewed" | "signed"; by?: string; at?: string; signed?: boolean };
export type State = Known["state"];
export type Draft<T = string> = { id: number; mine: boolean; by?: string; state: string; value: T };
export type Languages = Record<string, string>;

export const STATE: Record<State, [string, string]> = { original: ["The original", "tag"], ai: ["Written by an AI, nobody has reviewed it", "tag wait"], changed: ["The original has changed", "tag bad"], reviewed: ["Reviewed", "tag good"], signed: ["Not reviewed by a native speaker", "tag wait"] };
export const SHORT: Partial<Record<State, string>> = { ai: "Written by an AI", changed: "Original changed", reviewed: "Reviewed", signed: "Not by a native speaker" };
export const day = (at: string) => { const d = new Date(at); return d.toLocaleDateString("en-GB", { day: "numeric", month: "long", ...(d.getFullYear() === new Date().getFullYear() ? {} : { year: "numeric" }) }); };
export const path = (...rest: string[]) => `/words/${rest.map(encodeURIComponent).join("/")}`;
/** What this person has already written in a draft of theirs */
export const open = <T,>(drafts: Draft<T>[]) => drafts.find(d => d.mine && d.state !== "in_review")?.value;
/** The words of a table, or of a text: what is read of them by itself */
export type Lists = { languages: Languages; reviews: string[] };

export function Heading({ now, title, note, languages, reviews }: Lists & { now: string; title: string; note: string }) {
  const tabs = [["", "Words of customers", "/words"], ["texts", "Fixed texts", "/words/texts"], ...reviews.map(x => [x, `Review ${languages[x]}`, path("review", x)])];
  return <div className="stack"><div className="head"><div><h1>{title}</h1><p className="note">{note}</p></div></div>
    <nav className="tabs" aria-label="Words and texts">{tabs.map(([key, name, to]) => <To key={key} href={to} aria-current={key === now ? "page" : undefined}>{name}</To>)}</nav></div>;
}
export const Trail = ({ children }: { children?: ReactNode }) => <Crumbs><To href="/words">Words and texts</To>{children}</Crumbs>;

/** A text in pieces: what is between braces is filled in by the program */
export const pieces = (value: string) => value.split(/(\{\w+\})/).filter(Boolean).map(x => /^\{\w+\}$/.test(x) ? { blank: x.slice(1, -1) } : { text: x });
export const named = (blank: string) => blank.replaceAll("_", " ");
export const Filled = ({ value, lang, large }: { value: string; lang?: string; large?: boolean }) => <p className={large ? "said-text large" : "said-text"} lang={lang}>{pieces(value).map((x, n) => x.blank ? <span key={n} className="blank">{named(x.blank)}</span> : x.text)}</p>;

/** What is known of a text in a language */
export function Knows({ x }: { x: Known }) {
  const [says, cls] = STATE[x.state], by = `by ${x.by} on ${x.at && day(x.at)}`;
  if (x.state === "reviewed") return <span className={cls}>Reviewed {by}</span>;
  if (x.state === "signed" || x.signed) return <span className="row"><span className="note">Signed {by}</span><span className={cls}>{says}</span></span>;
  return <span className={cls}>{says}</span>;
}
/** The drafts that already have another text */
export const Others = ({ drafts }: { drafts: Draft<string | string[]>[] }) => <>{drafts.map(d => <p key={d.id} className="notice">{d.mine ? "Your draft" : `A draft by ${d.by || "somebody"}`} {d.state === "in_review" ? "waits for a signature and says" : "says"}: {[d.value].flat().join(", ")} <To href={`/drafts/${d.id}`}>See the draft</To></p>)}</>;
/** `draft`: the one where it was saved. null: it is again as customers get it */
export const Saved = ({ draft }: { draft: number | null }) => <div className="notice good"><p>{draft ? "Saved in your draft. Customers get it when somebody signs it." : "It is as customers get it now, so there is nothing to sign."}</p>{draft && <To className="button" href={`/drafts/${draft}`}>See the draft</To>}</div>;
export type Put<T> = { draft: number | null; value: T };
export const put = <T,>(desk: Desk, path: string, value: T, was: T) => desk.call<Put<T>>("words_put", { path, value, was });
