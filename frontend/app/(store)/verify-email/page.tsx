import type { Metadata } from "next";
import { VerifyEmail } from "@/components/account/auth";

export const metadata: Metadata = { title: "Confirm your email", robots: { index: false } };
export default function Page() { return <VerifyEmail />; }
