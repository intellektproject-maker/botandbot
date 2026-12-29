import type { Metadata } from "next";
import { Returns } from "@/components/account/orders";

export const metadata: Metadata = { title: "Returns and refunds", robots: { index: false } };
export default function Page() { return <Returns />; }
