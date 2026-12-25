// What this browser remembers of who has signed in. The scripts of the pages cannot read it, and Python checks it in each call: here it is only kept.
import { cookies } from "next/headers";
import type { Going } from "./sign-on";

const DAY = 8 * 60 * 60, SOON = 10 * 60;      // seconds: a working day, as in desk/sign_on.py, and what one may take to sign in
export const WHO = "ontall-who";
const BYE = "ontall-bye", OUT = "ontall-out", going = (state: string) => `ontall-going-${state}`;
const LONGEST = 3800;      // a browser drops a cookie of more than 4096 bytes without a word
export type Missed = "work" | "sign-on";

const kept = (maxAge: number, path = "/") => ({ httpOnly: true, sameSite: "lax" as const, secure: !!process.env.WEB_URL?.startsWith("https:"), maxAge, path });

/** Remembers that somebody has gone to sign in, and which page they wanted. One for each time, so that several pages opened at once do not mix. It is kept longer than what one may take, so that whoever comes back late begins again for the same page */
export const leaving = async (g: Going, to: string) => { (await cookies()).set(going(g.state), JSON.stringify({ ...g, to, at: Date.now() }), kept(DAY, "/sign-in")); };
/** What `leaving` remembered, only once. `late`: they have taken too long, so it no longer counts */
export async function returning(state: string | null): Promise<(Going & { to: string; late: boolean }) | null> {
  const jar = await cookies(), name = going(state ?? ""), said = jar.get(name)?.value;
  if (!said) return null;
  jar.set(name, "", kept(0, "/sign-in"));
  const { at, ...rest } = JSON.parse(said);
  return { ...rest, late: !(Date.now() - at < SOON * 1000) };
}

export async function enter(token: string) {
  if (token.length > LONGEST) throw new Error(`What the sign-on says of a person has ${token.length} characters, and a browser keeps ${LONGEST}. Ask it to say less: only who they are is needed.`);
  const jar = await cookies();
  jar.set(WHO, token, kept(DAY)); jar.delete(OUT);
}

/** Forgets who was here. `last`: nothing else has to be done in this web, so what the sign-on needs to forget them is not kept */
export async function forget({ missed = [], last }: { missed?: Missed[]; last?: boolean } = {}) {
  const jar = await cookies(), token = jar.get(WHO)?.value;
  jar.delete(WHO); jar.set(OUT, missed.join() || "all", kept(DAY));
  if (last) jar.set(BYE, "", kept(0, "/sign-out")); else if (token) jar.set(BYE, token, kept(SOON, "/sign-out"));
}

/** Whether somebody signed out in this browser and nobody has come in since: what still knows them. null if not */
export async function out(): Promise<Missed[] | null> {
  const said = (await cookies()).get(OUT)?.value;
  return said ? said.split(",").filter(x => x !== "all") as Missed[] : null;
}
export const bye = async () => (await cookies()).get(BYE)?.value;
export const signedIn = async () => (await cookies()).get(WHO)?.value;
