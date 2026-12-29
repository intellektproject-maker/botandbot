import type { Metadata } from "next";
import { Forgot } from "@/components/account/auth";

export const metadata: Metadata = { title: "Reset your password", robots: { index: false } };
export default function Page() { return <Forgot />; }
