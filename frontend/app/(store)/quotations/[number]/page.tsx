import type { Metadata } from "next";
import { QuotationView } from "@/components/content/quotation-view";

export const metadata: Metadata = { title: "Quotation", robots: { index: false }, referrer: "no-referrer" };
export default async function Page({ params }: { params: Promise<{ number: string }> }) { return <div className="wrap max-w-4xl py-10"><QuotationView number={encodeURIComponent((await params).number)} /></div>; }
