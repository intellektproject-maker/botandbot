import type { Metadata } from "next";
import { Invoices } from "@/components/account/orders";

export const metadata: Metadata = { title: "Invoices", robots: { index: false } };
export default function Page() { return <Invoices />; }
