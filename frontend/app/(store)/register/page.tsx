import type { Metadata } from "next";
import { SignUp } from "@/components/account/auth";

export const metadata: Metadata = { title: "Create an account", robots: { index: false } };
export default function Page() { return <SignUp />; }
