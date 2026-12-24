"use client";
// What the server says of a complaint, and what its queue and its page share.
import type { Case } from "../cases/shared";

export type Due = { says: string; late?: boolean; unknown?: boolean; hurry?: boolean };
export type Reading = { good: boolean | null; read_by?: string; note?: string; text: string; language: string };
export type Written = { text: string; language: string; original?: string; written_in?: string };
export type Seen = Written & { can_send: boolean; language_name: string; readers: string[]; outcome: string; next: string; read?: Reading | null };
export type Complaint = {
  number: string; title: string; subject: string; country: string; speaks: string; language: string; state: keyof typeof TAG; state_says: string; due: Due; case: Case & { id: string }; at: string; text: string; translation?: { text: string } | null; price?: number | null; answer?: Written | null; answered_at: string; apart: boolean;
  missing?: string; next: string; readers: string[]; readings: Reading[]; decision: { outcome?: string; why?: string; done?: string; by?: string }; outcomes: Record<string, string>; ways: Record<string, string>; notes: { by: string; at: string; text: string }[];
  others: { team: string; by?: string; number: string; at: string; state_says: string; needs: string; outcome?: string; did: string[] }[] };

export const TAG = { received: "", looking: "wait", waiting_customer: "wait", answered: "good", closed: "good" };
export const By = ({ due }: { due: Due }) => <span className={due.late || due.unknown ? "tag bad" : due.hurry ? "tag wait" : undefined}>{due.says}</span>;
export const Text = ({ lang, cls = "", children }: { lang?: string; cls?: string; children: string }) => <p className={`said-text${cls && ` ${cls}`}`} lang={lang || undefined}>{children}</p>;
