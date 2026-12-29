import { ArrowRight } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { studio } from "@/components/art";
import { cn, inr, plural, titleCase } from "@/lib/format";
import type { ProjectCard as P } from "@/lib/types";

export function ProjectCard({ p, big }: { p: P; big?: boolean }) {
  return (
    <Link href={`/projects/${p.slug}`} className="card group panel relative flex h-full flex-col overflow-hidden transition-shadow duration-300 hover:shadow-lift">
      <span className={cn("relative block overflow-hidden bg-tile", big ? "aspect-[4/3] md:aspect-auto md:min-h-64 md:flex-1" : "aspect-[4/3]")}><Image src={p.image || studio(p.art)} alt="" fill sizes={big ? "(min-width:1024px) 680px, 100vw" : "(min-width:1024px) 330px, 100vw"} className={cn("shot", p.image ? "object-cover" : "object-contain")} /></span>
      <span className={cn("flex flex-col p-4", big ? "sm:p-6" : "flex-1")}>
        <span className="num text-[13px] text-muted">{titleCase(p.skill_level)}, {plural(p.build_hours, "hour")}</span>
        <span className={cn("display mt-1", big ? "text-2xl sm:text-[1.75rem]" : "text-[1.0625rem]")}>{p.title}</span>
        <span className={cn("mt-1.5 text-muted", big ? "max-w-xl" : "line-clamp-2 text-sm")}>{p.summary}</span>
        <span className="mt-auto flex items-center justify-between gap-3 pt-3.5 text-sm"><span className="num">{p.complete ? <><b className="text-base">{inr(p.cost)}</b> <span className="text-muted">for {plural(p.part_count, "part")}</span></> : <span className="text-muted">{plural(p.part_count, "part")} and wiring</span>}</span><ArrowRight className="size-4.5 text-muted transition group-hover:translate-x-0.5 group-hover:text-link" aria-hidden /></span>
      </span>
    </Link>
  );
}
