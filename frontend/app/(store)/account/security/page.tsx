import type { Metadata } from "next";
import { Security } from "@/components/account/security";

export const metadata: Metadata = { title: "Profile and security", robots: { index: false } };
export default function Page() { return <Security />; }
