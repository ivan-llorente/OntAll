// GET /docs/<file>: the files of docs/, for the pictures of the documentation and for the tour.
import { forward, place } from "@/lib/server";

export const GET = async (request: Request, { params }: RouteContext<"/docs/[...path]">) => forward(request, place("docs", (await params).path));
