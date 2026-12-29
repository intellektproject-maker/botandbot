import type { Metadata } from "next";
import { Overview } from "@/components/account/overview";

export const metadata: Metadata = { title: "My account", robots: { index: false } };
export default function Page() { return <Overview />; }
