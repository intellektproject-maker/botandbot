import type { Metadata } from "next";
import { Notifications } from "@/components/account/overview";

export const metadata: Metadata = { title: "Notifications", robots: { index: false } };
export default function Page() { return <Notifications />; }
