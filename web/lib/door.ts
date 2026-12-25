// What the steps of signing in and out share: where this web and the other one of the portal are, and how to go from one step to the next.
// To sign out, the two webs know three addresses of each other, the same in both: /sign-out/next forgets the person and goes back to the other web,
// /sign-out/end takes them to the sign-on to be forgotten there too, and /signed-out says it. To go to another product, /go/<product> is the same idea: it sees first whether it answers.
import { ours } from "./server";

const WAITS = 2000;      // milliseconds for the other web to answer, when somebody signs out or goes to it

/** Where Work and Team knowledge are. Without WORK_URL, this web is alone */
export const other = (path: string) => process.env.WORK_URL ? new URL(path, process.env.WORK_URL) : null;
/** Asked before sending somebody there, who would be left in a broken page */
export const answers = async (url: URL) => fetch(url, { redirect: "manual", cache: "no-store", signal: AbortSignal.timeout(WAITS) }).then(r => r.status < 400, () => false);

/** A page of this web, or the home page if the address would lead out of it */
export function inside(to: string | null | undefined): string {
  const HERE = "http://here.invalid", url = to?.startsWith("/") && URL.canParse(to, HERE) ? new URL(to, HERE) : null;
  return url?.origin === HERE && !url.pathname.startsWith("//") ? url.pathname + url.search + url.hash : "/";
}

/** An address of this web as the browser knows it: the server may have another one */
export const at = (request: Request, path: string) => new URL(path, ours(request));
export const send = (to: URL) => new Response(null, { status: 303, headers: { Location: to.href, "Cache-Control": "no-store" } });
/** Whether the form was in a page of this web */
export const own = (request: Request) => { const from = request.headers.get("origin"); return !from || from === ours(request).origin; };
/** The page that asks somebody to sign in, and says why if something went wrong */
export const ask = (request: Request, to: string, why?: "closed" | "no" | "again") => send(at(request, `/sign-in?${new URLSearchParams({ to, ...(why && { why }) })}`));
export const note = (e: Error) => console.error(`${e.message}${e.cause instanceof Error ? `: ${e.cause.message}` : ""}`);
