import type { Doc } from "./docs";

/** A page is found by what it is called, and by what its headings, its bold names and its features say. The best first, 20 at most */
export function search(pages: Doc[], asked: string) {
  const words = asked.toLowerCase().split(/\s+/).filter(Boolean);
  return pages.map(page => {
    const inside = [page.summary ?? "", ...(page.also ?? []), ...(page.headings ?? []).map(h => h.text), ...(page.labels ?? []), ...(page.features ?? [])].map(String), all = [page.title, ...inside].join("\n").toLowerCase();
    return { page, points: words.every(w => all.includes(w)) ? 1 + 5 * words.filter(w => page.title.toLowerCase().includes(w)).length + (page.pending ? 0 : 2) : 0, where: inside.find(x => words.every(w => x.toLowerCase().includes(w))) ?? "" };
  }).filter(x => x.points).sort((a, b) => b.points - a.points).slice(0, 20);
}
