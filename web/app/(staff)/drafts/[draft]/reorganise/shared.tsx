"use client";
// What the four ways to organise share: what the server knows of the article, what would come out, and what is chosen in each form.
import type { ReactNode } from "react";
import type { Desk } from "@/lib/desk";
import type { Engine } from "@/parts/parts";
import type { Lost } from "../../shared";

export const COMMON = "*";
export type Op = "move" | "split" | "join" | "own_answer";
export type Named = { id: string; name: string };
export type Alike = Named & { topic?: string };
type Question = { id: string; text: string; market: string };
export type Data = {
  draft: { title: string; revision: number; says?: string; waits: boolean }; article: Alike; can: { all: boolean; markets: string[] }; topics: (Named & { n: number; covers: string; department: string })[]; same_topic: Named[]; alike: Alike[]; with?: Alike; markets: Record<string, string>; longest: { about: number; name: number }; engine: Engine; cost?: number;
  divide: { texts: { market: string; used_in: string[]; sentences: Question[] }[]; questions: Question[] }; tests: { key: string; text: string; kind: string; country: string; language: string }[]; answers: { market: string; name: string; exists: boolean; own: boolean; answer: string }[] };
export type Choice = "A" | "B" | "common" | { text: string };
type Changed = { name: string; before: string[]; after: string[] };
export type Tried = {
  ready: boolean; says: string; pieces: { kind: string; id?: string; name: string; state: "changed" | "new" | "removed"; parts: Changed[] }[]; tests: unknown[]; unsure: number; lost: Lost; open: { at: string; text: string }[];
  notices: { kind: string; text: string; articles: Named[]; topic: string; removed: boolean }[]; rows: { market: string; name: string; a?: string; b?: string; own: string[]; same: boolean; figures: boolean; used_in: string[]; choice?: Choice; text?: string }[] };

/** Each form: `value` is what is chosen in it, that the page keeps, and `set` changes it. tried: what came out the last time */
export type Form<T> = { desk: Desk; id: number; data: Data; value: T; set: (change: Partial<T>) => void; tried: Tried | null };
export const Titled = ({ title, children }: { title: string; children: ReactNode }) => <section className="panel"><h2>{title}</h2>{children}</section>;
/** The topics that are left empty, and go too */
export const gone = (all: string[], topic: string, on: boolean) => on ? [...all, topic] : all.filter(x => x !== topic);
