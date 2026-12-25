// POST /portal/demands: the other web of the portal looks for the demands with a name. It brings its own key, as when it asks for one of them.
import { forward } from "@/lib/server";

export const POST = (request: Request) => forward(request, "/api/portal/demands", async () => ({ Authorization: request.headers.get("authorization") ?? "" }));
