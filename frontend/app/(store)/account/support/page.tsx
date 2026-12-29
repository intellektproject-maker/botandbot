import type { Metadata } from "next";
import { Tickets } from "@/components/account/tickets";

export const metadata: Metadata = { title: "My support tickets", robots: { index: false } };
export default function Page() { return <Tickets />; }
