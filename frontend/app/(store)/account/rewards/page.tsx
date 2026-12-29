import type { Metadata } from "next";
import { Rewards } from "@/components/account/overview";

export const metadata: Metadata = { title: "Reward points", robots: { index: false } };
export default function Page() { return <Rewards />; }
