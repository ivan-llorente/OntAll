// /how-it-works/tour: the address of the interactive tour.
import type { Metadata } from "next";
import { Tour } from "./tour";

export const metadata: Metadata = { title: "The interactive tour" };
export default () => <Tour />;
