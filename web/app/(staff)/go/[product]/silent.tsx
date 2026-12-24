"use client";
// Another product of the portal does not answer: which one, and that this one is still here.
import { Tell } from "@/frame/screen";

export const Silent = ({ name }: { name: string }) => <Tell title={`${name} isn't responding`} text="You can't open it right now. You can still use Company knowledge." work={{ name: "Try again", run: () => location.reload() }} />;
