// How the web reaches the program in Python, server.py: only from here, and never from the browser.
export const PYTHON = process.env.API_URL ?? "http://127.0.0.1:8000";
const HERE = new Set(["localhost", "127.0.0.1", "[::1]"]);
const BIGGEST = 30_000_000;      // the limit of server.py, which closes the connection without reading more
const refuse = (status: number, error: string) => Response.json({ error }, { status });

/** Whether it was asked for with an address of this computer. Other web pages open in the same browser must not be able to use this server. */
export const local = (host: string | null) => HERE.has((host ?? "").replace(/:\d+$/, ""));

/** Sends to Python what the browser asks for, with who asks, and gives back its answer as it is. */
export async function forward(request: Request, path: string) {
  if (!local(request.headers.get("host"))) return refuse(404, "not found");
  if (Number(request.headers.get("content-length")) > BIGGEST) return refuse(413, "This is too big: 20 MB at most.");
  const headers = new Headers();
  for (const name of ["content-type", "x-person"]) if (request.headers.has(name)) headers.set(name, request.headers.get(name)!);
  try {
    const answer = await fetch(PYTHON + path, { method: request.method, headers, body: request.method === "GET" ? undefined : await request.arrayBuffer(), cache: "no-store", redirect: "manual" });
    return new Response(answer.body, { status: answer.status, headers: { "Content-Type": answer.headers.get("content-type") ?? "application/octet-stream" } });
  } catch { return refuse(502, "The server does not answer. Is server.py running?"); }
}
/** The address of a file or a call in Python. Each part goes written again, so that none can lead out of its folder. */
export const place = (folder: string, parts: string[]) => `/${folder}/${parts.map(encodeURIComponent).join("/")}`;
