"use client";
// What is shown when a page breaks while it is painted.
import { Tell } from "@/frame/screen";

export default ({ reset }: { error: Error; reset: () => void }) => <Tell title="This page did not open" text="The server does not answer, or something failed while painting it. Is server.py running?" work={{ name: "Try again", run: () => { reset(); location.reload(); } }} />;
