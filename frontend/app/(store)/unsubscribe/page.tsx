import type { Metadata } from "next";
import { Unsubscribe } from "@/components/account/auth";

export const metadata: Metadata = { title: "Unsubscribe", robots: { index: false } };
export default function Page() { return <Unsubscribe />; }
