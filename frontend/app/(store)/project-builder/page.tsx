import type { Metadata } from "next";
import { Builder } from "@/components/projects/builder";
import { Crumbs, Heading } from "@/components/ui/bits";
import { get } from "@/lib/server";
import type { ProjectCard } from "@/lib/types";

export const metadata: Metadata = { title: "Project Builder: from idea to parts list", description: "Tell us what you want to build and your budget. Get parts that work together, the wiring and the total cost.", alternates: { canonical: "/project-builder" } };
export default async function Page() { return <div className="wrap pb-10"><Crumbs items={[{ name: "Project Builder" }]} /><Heading as="h1" title="What will you build?" sub="Describe your idea and your budget. You get a parts list from our stock, compatibility checks and wiring." /><Builder templates={await get<ProjectCard[]>("/projects", 60)} /></div>; }
