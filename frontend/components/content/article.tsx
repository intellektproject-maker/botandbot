import Image from "next/image";
import Link from "next/link";
import { studio } from "@/components/art";
import { day, titleCase } from "@/lib/format";
import type { PostCard } from "@/lib/types";

/** HTML from the admin editor. The API cleans it with an allow-list before it is stored, so scripts and event handlers never reach here. */
export const Prose = ({ html, className = "" }: { html: string; className?: string }) => <div className={`prose-shop ${className}`} dangerouslySetInnerHTML={{ __html: html }} />;

const ART: Record<string, string> = { guide: "uno", tutorial: "robot", news: "kit-arduino" };
export function PostTile({ p }: { p: PostCard }) {
  return (
    <Link href={`/guides/${p.slug}`} className="card group panel flex h-full flex-col overflow-hidden transition-shadow duration-300 hover:shadow-lift">
      <span className="relative block aspect-[16/9] overflow-hidden bg-tile"><Image src={p.cover_url || studio(ART[p.kind] ?? "uno")} alt="" fill sizes="(min-width:768px) 440px, 100vw" className={p.cover_url ? "shot object-cover" : "shot object-contain"} /></span>
      <span className="flex flex-1 flex-col p-4 sm:p-5"><span className="text-[13px] text-muted">{titleCase(p.kind)}, {day(p.published_at)}</span><span className="display mt-1.5 text-lg leading-snug group-hover:text-link">{p.title}</span><span className="mt-2 line-clamp-2 text-[length:var(--body)] text-muted">{p.excerpt}</span></span>
    </Link>
  );
}
