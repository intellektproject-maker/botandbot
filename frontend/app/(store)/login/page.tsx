import type { Metadata } from "next";
import { Login } from "@/components/account/auth";

export const metadata: Metadata = { title: "Sign in", robots: { index: false } };
export default function Page() { return <Login />; }
