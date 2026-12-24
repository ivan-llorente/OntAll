// POST /sign-out: out of every product in this browser. First here, whatever happens later; then in the other web; at the end, in the company's sign-on.
import { answers, at, other, own, send } from "@/lib/door";
import { forget } from "@/lib/session";

export async function POST(request: Request) {
  if (!own(request)) return new Response(null, { status: 403 });
  const next = other("/sign-out/next"), there = next && await answers(next);
  await forget({ missed: next && !there ? ["work"] : [] });
  if (next && !there) console.error(`Somebody signed out, and ${next.origin} did not answer`);
  return send(there ? next : at(request, "/sign-out/end"));
}

export const GET = (request: Request) => send(at(request, "/"));      // signing out is pressed, never followed
