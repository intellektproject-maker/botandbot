import type { Metadata } from "next";
import { ResetPassword } from "@/components/account/auth";

export const metadata: Metadata = { title: "Choose a new password", robots: { index: false } };
export default function Page() { return <ResetPassword />; }
