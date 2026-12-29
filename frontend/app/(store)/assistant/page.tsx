import type { Metadata } from "next";
import { Assistant } from "@/components/projects/assistant";
import { Crumbs, Heading } from "@/components/ui/bits";

export const metadata: Metadata = { title: "Ask the assistant", description: "Ask which parts fit your project. Answers use our live catalogue, prices and stock.", alternates: { canonical: "/assistant" } };
export default function Page() { return <div className="wrap max-w-4xl pb-10"><Crumbs items={[{ name: "Assistant" }]} /><Heading as="h1" title="Ask about parts and projects" /><Assistant /></div>; }
