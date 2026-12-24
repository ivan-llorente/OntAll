// GET /sign-out/next: somebody has signed out in the other web. They are forgotten here too, and go back there.
import { at, other, send } from "@/lib/door";
import { forget } from "@/lib/session";

export async function GET(request: Request) {
  await forget({ last: true });
  return send(other("/sign-out/end") ?? at(request, "/signed-out"));
}
