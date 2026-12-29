import type { Metadata } from "next";
import { ProjectCard } from "@/components/shop/project-card";
import { Crumbs, Heading } from "@/components/ui/bits";
import { get } from "@/lib/server";
import type { ProjectCard as P } from "@/lib/types";

export const metadata: Metadata = { title: "Robotics and electronics projects with parts lists", description: "Pick a project, see the wiring and every part, and buy it all in one tap.", alternates: { canonical: "/projects" } };
export default async function Page() {
  const all = await get<P[]>("/projects", 60);
  return <div className="wrap pb-10"><Crumbs items={[{ name: "Projects" }]} /><Heading as="h1" title="Pick something to build" sub="Every project comes with a parts list, wiring and compatibility checks. Add the whole list to your cart, or only what you don't have." /><ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{all.map((p) => <li key={p.slug} className="reveal"><ProjectCard p={p} /></li>)}</ul></div>;
}
