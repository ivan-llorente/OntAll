// How things are said on every page: numbers, dates, lists and the names of what the program calls in its own way.
export const words = (x: unknown) => String(x).replaceAll("_", " ").replaceAll("-", " ");
export const capital = (x: string) => x.charAt(0).toUpperCase() + x.slice(1);
export const sort = (kind: string) => kind === "document" ? "Words and fixed texts" : kind === "setting" ? "Settings" : kind === "autonomy" ? "Autonomy" : capital(words(kind));     // what a piece is
export const when = (at: string) => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZoneName: "short" });
export const moment = (at: string) => new Date(at).toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZoneName: "short" });      // with its year
export const and = (names: string[]) => new Intl.ListFormat("en-GB").format(names);
export const or = (names: string[]) => new Intl.ListFormat("en-GB", { type: "disjunction" }).format(names);
export const many = (n: number, word: string) => `${n.toLocaleString("en-GB")} ${word}${n === 1 ? "" : "s"}`;
