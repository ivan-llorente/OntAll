// GET /sign-in/start?to=<page>: to the company's sign-on. With &quietly=1 nobody is asked anything: whoever has already signed in to another product goes straight on.
import { ask, at, inside, note, send } from "@/lib/door";
import { leaving, out } from "@/lib/session";
import { Closed, go } from "@/lib/sign-on";

export async function GET(request: Request) {
  const query = new URL(request.url).searchParams, to = inside(query.get("to")), quietly = query.has("quietly");
  if (quietly && (await out())?.includes("sign-on")) return ask(request, to);      // the last person signed out and the sign-on did not forget them: it would let the next one in with their name
  try {
    const { to: there, going } = await go(at(request, "/sign-in/callback"), quietly);
    await leaving(going, to);
    return send(there);
  } catch (e) { if (!(e instanceof Closed)) throw e; note(e); return ask(request, to, quietly ? undefined : "closed"); }
}
