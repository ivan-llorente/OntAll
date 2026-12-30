"use client";
// What the pages of a draft share: what the server says of one, where it is, and how its hours are written.
import type { ReactNode } from "react";
import { Crumbs } from "@/parts/parts";
import type { Against } from "@/parts/disagree";
import { To } from "@/parts/to";

export type Body = Record<string, any> & { markets?: string[]; by_market?: Record<string, Record<string, any>> };      // each field has a type of its own, in model.yaml
export type Field = { name: string; label: string; wanted: string; internal?: boolean };
export type Change = { field: string; name: string; before: string[]; after: string[] };
export type Piece = {
  kind: string; id: string; name: string; department: string; state: "published" | "changed" | "new" | "removed"; body: Body; fields: Field[]; changes: Change[]; gaps: { field: string; text: string }[]; notices: { field: string; text: string }[];
  can: { common: boolean; markets: string[] }; undo: boolean; written_here: boolean; topic?: { id: string; name: string; made: boolean; articles: number }; maps: { name: string; before: string; after: string }[];
  others: { id: number; text: string }[]; moved?: { gone: boolean; differences: { name: string; began: string; published: string; yours: string }[] } };
export type Lost = { text: string; where: string }[];
export type Step = { id: number; says: string; by: string; lost: Lost; unsure: number };
export type Data = {
  draft: { id: number; title: string; state: string; revision: number; updated: string; authors: string[]; mine: boolean; write: boolean; waits: boolean; says?: string; conversation?: string; signal?: { id: number; invented: boolean; phrases: { text: string; language: string }[] }; goes_back?: { says: string; wrong?: string } };
  piece?: Piece; topic?: Piece; disagree?: Against; pieces: { kind: string; id: string; name: string; state: "changed" | "new" | "removed" }[]; markets: Record<string, string>; choices: Record<string, { id: string; name: string }[]>; problems: { kind: string; card: string; field: string; text: string }[]; left: string[]; steps: Step[];
  variants: { kind: string; id: string; name: string; markets: { id: string; name: string }[] }[]; sees?: { topic?: string; own: boolean; listed: boolean; line: string; limit: number; near: string[]; notices: string[]; market: string; articles: { name: string; n: number }[] } };
/** One of the pieces of a draft */
export type At = { kind: string; card: string };

export const clock = (at: string) => new Date(at).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
export const hour = (at: string) => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
export const Trail = ({ children }: { children?: ReactNode }) => <Crumbs><To href="/content">Content</To><To href="/drafts">Drafts</To>{children}</Crumbs>;
