import type { Metadata } from "next";
import { BomTool } from "@/components/projects/bom";
import { Crumbs, Heading } from "@/components/ui/bits";

export const metadata: Metadata = { title: "BOM tool: upload or paste a parts list", description: "Paste your bill of materials and match it to parts in stock.", alternates: { canonical: "/bom" } };
export default function Page() { return <div className="wrap pb-10"><Crumbs items={[{ name: "BOM tool" }]} /><Heading as="h1" title="Upload or paste a parts list" sub="We match every line to parts we sell, with prices and stock." /><BomTool /></div>; }
