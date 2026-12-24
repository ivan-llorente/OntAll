// What the page of every action and that of one share: the four states and how the rest is said.
import { or } from "@/lib/words";

export type State = "off" | "person" | "shadow" | "chat";
export type Phase = { state: State; share: number; says: string };
export const TAG: Record<State, string> = { off: "tag bad", person: "tag", shadow: "tag wait", chat: "tag good" };
export const able = (names: string[]) => names.length ? or(names.map(x => x === "You" ? "you" : x)) : "nobody now";      // to sign
export const path = (action: string) => `/autonomy/${encodeURIComponent(action)}`;
