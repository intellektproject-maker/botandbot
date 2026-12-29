import type { Metadata } from "next";
import { Quotations } from "@/components/account/overview";

export const metadata: Metadata = { title: "Quotations", robots: { index: false } };
export default function Page() { return <Quotations />; }
