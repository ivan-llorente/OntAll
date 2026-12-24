// The documentation of docs/, asked of Python: its index, as docs.py makes it, and each page in Markdown.
import { cache } from "react";
import { redirect } from "next/navigation";
import { PYTHON, signed } from "./server";

export type Doc = { path: string; title: string; summary?: string; also?: (string | number)[]; headings?: { id: string; text: string }[]; labels?: string[]; pending?: boolean; features?: string[]; covers?: Record<string, string[]> };
export type Section = { id: string; name: string; groups: { name: string; pages: Doc[] }[] };
export type Index = { alone: Doc[]; sections: Section[] };

async function get(name: string) {
  const answer = await fetch(`${PYTHON}/docs/${name}`, { headers: await signed(), cache: "no-store" });
  if (answer.status === 401) redirect("/sign-in?to=/how-it-works");
  if (!answer.ok) throw new Error(`The documentation did not come: ${name}`);
  return answer;
}
export const index = cache(async (): Promise<Index> => (await get("index.json")).json());
export const text = async (path: string) => (await (await get(`${path}.md`)).text()).replace(/^---\n.*?\n---\n/s, "");

export async function find(path: string): Promise<{ page?: Doc; section?: Section; group?: string }> {
  const { alone, sections } = await index(), page = alone.find(p => p.path === path);
  if (page) return { page };
  for (const section of sections) for (const g of section.groups) for (const page of g.pages) if (page.path === path) return { page, section, group: g.name };
  return {};
}
export const pathOf = (parts?: string[]) => parts?.map(decodeURIComponent).join("/") || "start";
export const addressIn = (path: string) => path === "start" ? "/how-it-works" : `/how-it-works/${path}`;
