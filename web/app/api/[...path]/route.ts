// POST /api/<name>: what the pages ask of the program in Python. It checks the permissions, and here nothing is decided.
import { forward, place } from "@/lib/server";

export const POST = async (request: Request, { params }: RouteContext<"/api/[...path]">) => forward(request, place("api", (await params).path));
