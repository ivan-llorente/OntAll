// POST /portal/demand: the other web of the portal asks for a demand, to show it beside the work. It brings its own key, that Python checks, and what a browser says of who has signed in is not looked at.
import { forward } from "@/lib/server";

export const POST = (request: Request) => forward(request, "/api/portal/demand", async () => ({ Authorization: request.headers.get("authorization") ?? "" }));
