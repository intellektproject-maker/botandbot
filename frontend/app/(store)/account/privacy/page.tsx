import type { Metadata } from "next";
import { Privacy } from "@/components/account/privacy";

export const metadata: Metadata = { title: "Your data and privacy", robots: { index: false } };
export default function Page() { return <Privacy />; }
