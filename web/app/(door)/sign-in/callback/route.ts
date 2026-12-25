// GET /sign-in/callback: the sign-on brings somebody back, and they go on to the page that they wanted.
import { ask, at, inside, note, send } from "@/lib/door";
import { enter, out, returning, signedIn } from "@/lib/session";
import { Closed, come } from "@/lib/sign-on";

export async function GET(request: Request) {
  const { search, searchParams } = new URL(request.url), going = await returning(searchParams.get("state")), to = inside(going?.to);
  if (!going) return await signedIn() ? send(at(request, "/")) : ask(request, "/", await out() ? undefined : "again");      // the browser may have gone back to it, after signing in or out: that is no fault
  if (going.late) return await signedIn() ? send(at(request, to)) : ask(request, to, "again");
  try {
    const who = await come(at(request, `/sign-in/callback${search}`), going);
    if (typeof who === "string") return ask(request, to, who === "ask" ? undefined : who);
    await enter(who.token);
    return send(at(request, to));
  } catch (e) { if (!(e instanceof Closed)) throw e; note(e); return ask(request, to, "closed"); }
}
