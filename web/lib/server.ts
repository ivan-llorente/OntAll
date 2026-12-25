// How the web reaches the program in Python, server.py: only from here, and never from the browser.
import { signedIn } from "./session";

export const PYTHON = process.env.API_URL ?? "http://127.0.0.1:8000";
const HERE = new Set(["localhost", "127.0.0.1", "[::1]"]);
const BIGGEST = 30_000_000;      // the limit of server.py, which closes the connection without reading more
const refuse = (status: number, error: string) => Response.json({ error }, { status });

/** Where this web is for whoever opens it: WEB_URL, or this computer. */
const FAR = process.env.WEB_URL ? new URL(process.env.WEB_URL) : null;
export const ours = (request: Request) => FAR ?? new URL(`http://${request.headers.get("host")}`);

/** Whether it was asked for with an address of this computer, or with that of WEB_URL. Other web pages open in the same browser must not be able to use this server. */
export const local = (host: string | null) => HERE.has((host ?? "").replace(/:\d+$/, "")) || !!FAR && host === FAR.host;

/** Who asks, as the sign-on signed it. What the browser says of itself is not looked at. */
export const signed = async (): Promise<Record<string, string>> => { const token = await signedIn(); return token ? { Authorization: `Bearer ${token}` } : {}; };

/** Sends to Python what the browser asks for, with who asks, and gives back its answer as it is. `who`: what says who asks, if it is not whoever has signed in here */
export async function forward(request: Request, path: string, who = signed) {
  if (!local(request.headers.get("host"))) return refuse(404, "not found");
  if (Number(request.headers.get("content-length")) > BIGGEST) return refuse(413, "This is too big: 20 MB at most.");
  const headers = new Headers(await who()), kind = request.headers.get("content-type");
  if (kind) headers.set("content-type", kind);
  try {
    const answer = await fetch(PYTHON + path, { method: request.method, headers, body: request.method === "GET" ? undefined : await request.arrayBuffer(), cache: "no-store", redirect: "manual" });
    return new Response(answer.body, { status: answer.status, headers: { "Content-Type": answer.headers.get("content-type") ?? "application/octet-stream", "Cache-Control": "no-store" } });
  } catch { return refuse(502, "The server does not answer. Is server.py running?"); }
}
/** The address of a file or a call in Python. Each part goes written again, so that none can lead out of its folder. */
export const place = (folder: string, parts: string[]) => `/${folder}/${parts.map(encodeURIComponent).join("/")}`;
