// GET /sign-out/end: the last step, once the other web has forgotten them. The company's sign-on forgets them in this browser, and brings them back to be told.
import { at, note, send } from "@/lib/door";
import { bye, forget, out } from "@/lib/session";
import { Closed, leave } from "@/lib/sign-on";

export async function GET(request: Request) {
  const missed = await out(), done = at(request, "/signed-out"), token = await bye();
  if (!missed) return send(at(request, "/"));
  const there = await leave(done, token).catch(e => { if (!(e instanceof Closed)) throw e; note(e); return null; });
  await forget({ missed: there ? missed : [...missed, "sign-on"], last: true });
  return send(there ?? done);
}
