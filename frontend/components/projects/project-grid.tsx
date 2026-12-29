"use client";
import { useState } from "react";
import { ProjectCard } from "@/components/shop/project-card";
import { AnimatePresence, m } from "@/components/ui/motion";
import { cn, titleCase } from "@/lib/format";
import type { ProjectCard as P } from "@/lib/types";

/** All projects, with a choice of level. */
export function ProjectGrid({ items }: { items: P[] }) {
  const levels = ["beginner", "intermediate", "advanced"].filter((l) => items.some((p) => p.skill_level === l)), [level, setLevel] = useState(""), list = level ? items.filter((p) => p.skill_level === level) : items;
  return (
    <>
      <div className="mb-5 flex flex-wrap gap-2" role="group" aria-label="Level">{["", ...levels].map((l) => <button key={l} type="button" aria-pressed={level === l} onClick={() => setLevel(l)} className={cn("min-h-10 rounded-md border px-4 text-[length:var(--body)] font-medium transition", level === l ? "border-ink bg-ink text-bg" : "hover:border-ink")}>{l ? titleCase(l) : "All levels"} <span className="num opacity-70">{l ? items.filter((p) => p.skill_level === l).length : items.length}</span></button>)}</div>
      <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3"><AnimatePresence initial={false} mode="popLayout">{list.map((p) => <m.li key={p.slug} layout="position" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.25 }}><ProjectCard p={p} /></m.li>)}</AnimatePresence></ul>
    </>
  );
}
