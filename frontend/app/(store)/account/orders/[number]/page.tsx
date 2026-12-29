import type { Metadata } from "next";
import { OrderView } from "@/components/checkout/order-view";

export const metadata: Metadata = { title: "Order", robots: { index: false } };
export default async function Page({ params }: { params: Promise<{ number: string }> }) { return <OrderView number={(await params).number} account />; }
