import type { Metadata } from "next";
import { OrderView } from "@/components/checkout/order-view";

export const metadata: Metadata = { title: "Your order", robots: { index: false } };
export default async function Page({ params }: { params: Promise<{ number: string }> }) { return <div className="wrap max-w-5xl pb-10 pt-6"><OrderView number={(await params).number} /></div>; }
