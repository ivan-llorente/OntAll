// The way back to the work from which somebody came to read a demand: `back` in the address, an address of the other web of the portal.
// It is a piece of that web and nothing else, and its name comes from it: no text of an address is shown as if this web said it.
const PIECES: Record<string, { product: "work" | "team-knowledge"; parts: number[] }> = {      // `parts`: how many an address of a piece has after the first
  initiatives: { product: "work", parts: [1] }, epics: { product: "work", parts: [1, 2] }, stories: { product: "work", parts: [1] }, repos: { product: "team-knowledge", parts: [2, 3, 4, 5, 6, 7, 8] } };
const LONGEST = 300;      // letters
export type Back = { product: string; path: string; name: string };

/** Where `said` leads and how it is called, or null if it is no piece of the other web */
export function backTo(said: string | null | undefined): Back | null {
  if (!said || said.length > LONGEST || !/^\/[a-z]/.test(said) || !URL.canParse(said, "http://there.invalid")) return null;
  const url = new URL(said, "http://there.invalid"), [first, ...rest] = url.pathname.split("/").filter(Boolean).map(x => { try { return decodeURIComponent(x); } catch { return x; } });
  const piece = url.origin === "http://there.invalid" && Object.hasOwn(PIECES, first ?? "") ? PIECES[first] : null;
  if (!piece || !piece.parts.includes(rest.length)) return null;
  const name = first !== "repos" ? rest[0] : rest.length < 4 ? rest.slice(0, 2).join("/") : rest.slice(3).join("/").replaceAll("\u001f", ", ");
  return { product: piece.product, path: url.pathname + url.search + url.hash, name: /^[a-z]+-\d+$/i.test(name) ? name.toUpperCase() : name };
}
