// POST /portal/saying: the other web of the portal looks for the demands that say some words, to answer a question. It brings its own key, as when it asks for one of them.
import { forward } from "@/lib/server";

export const POST = (request: Request) => forward(request, "/api/portal/saying", async () => ({ Authorization: request.headers.get("authorization") ?? "" }));
