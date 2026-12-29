import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { studio } from "@/components/art";
import { Checks, Resources, Wiring } from "@/components/projects/details";
import { PartsPicker } from "@/components/projects/kit-list";
import { Badge, Crumbs } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { inr, plural, titleCase } from "@/lib/format";
import { get } from "@/lib/server";
import type { Project } from "@/lib/types";

type Props = { params: Promise<{ slug: string }> };
const load = async (p: Props) => get<Project>(`/projects/${encodeURIComponent((await p.params).slug)}`, 30);
export async function generateMetadata(props: Props): Promise<Metadata> { const p = await load(props); return { title: `${p.title}: parts list and wiring`, description: p.summary, alternates: { canonical: `/projects/${p.slug}` } }; }
export default async function Page(props: Props) {
  const p = await load(props);
  return (
    <div className="wrap pb-10"><Crumbs items={[{ name: "Projects", href: "/projects" }, { name: p.title }]} />
      <header className="panel grid overflow-hidden md:grid-cols-2">
        <div className="flex flex-col justify-center p-6 sm:p-10">
          <p className="flex flex-wrap gap-2"><Badge>{titleCase(p.skill_level)}</Badge><Badge>About {plural(p.build_hours, "hour")}</Badge>{p.controller && <Badge>{p.controller}</Badge>}</p>
          <h1 className="mt-4 text-3xl sm:text-[2.625rem]">{p.title}</h1><p className="mt-3 max-w-xl text-muted sm:text-lg">{p.summary}</p>
          <p className="num mt-5">{p.required.length > 0 && <><b className="text-2xl">{inr(p.cost)}</b>{" "}</>}<span className="text-muted">{p.complete ? `for ${plural(p.part_count, "part")}, incl. GST` : p.required.length ? `for the ${p.required.length} of ${p.part_count} parts we sell today, incl. GST` : `${plural(p.part_count, "part")}, listed below`}</span></p>
          <div className="mt-6 flex flex-wrap gap-3"><Button asChild><a href="#parts">See the parts</a></Button>{p.required.length > 0 && <Button asChild variant="outline"><Link href={`/project-builder?template=${p.slug}`}>Change this build</Link></Button>}</div>
        </div>
        <div className="relative order-first aspect-[4/3] bg-tile md:order-none"><Image src={p.image || studio(p.art)} alt="" fill loading="eager" fetchPriority="high" sizes="(min-width:768px) 680px, 100vw" className="object-cover" /></div>
      </header>
      <p className="mt-8 max-w-3xl whitespace-pre-line text-lg">{p.overview}</p>
      <div id="parts" className="mt-10 grid items-start gap-12 lg:grid-cols-[1.15fr_1fr]"><PartsPicker title={p.title} required={p.required} optional={p.optional} missing={p.missing} inputs={{ template: p.slug }} /><div className="space-y-10"><Checks items={p.checks} /><Wiring items={p.connections} /><Resources items={p.resources} /></div></div>
    </div>
  );
}
