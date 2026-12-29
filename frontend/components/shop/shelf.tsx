"use client";
import { ArrowLeft, ArrowRight } from "lucide-react";
import Link from "next/link";
import { Tabs } from "radix-ui";
import { useEffect, useRef, useState } from "react";
import { m } from "@/components/ui/motion";
import type { Card } from "@/lib/types";
import { ProductCard } from "./product-card";

/** The scrolling row with the arrows that move it, beside the title or below the cards. */
function Strip({ items, name, head }: { items: Card[]; name: string; head?: React.ReactNode }) {
  const row = useRef<HTMLUListElement>(null), [edge, setEdge] = useState({ start: true, end: true });
  const measure = () => { const r = row.current; if (r) setEdge({ start: r.scrollLeft < 8, end: r.scrollLeft + r.clientWidth > r.scrollWidth - 8 }); };
  useEffect(() => { measure(); addEventListener("resize", measure); return () => removeEventListener("resize", measure); }, []);
  const go = (d: number) => row.current?.scrollBy({ left: d * row.current.clientWidth * 0.85, behavior: "smooth" });
  const arrow = "grid size-10 place-items-center rounded-md border border-line bg-bg transition hover:border-ink disabled:opacity-30";
  const arrows = !(edge.start && edge.end) && <div className="hidden gap-1.5 sm:flex"><button type="button" className={arrow} onClick={() => go(-1)} disabled={edge.start} aria-label={`Scroll ${name} back`}><ArrowLeft className="size-4.5" /></button><button type="button" className={arrow} onClick={() => go(1)} disabled={edge.end} aria-label={`Scroll ${name} forward`}><ArrowRight className="size-4.5" /></button></div>;
  return (
    <>
      {head && <div className="mb-5 flex items-end gap-4">{head}{arrows}</div>}
      <ul ref={row} onScroll={measure} className="no-bar -mx-4 flex snap-x snap-mandatory gap-3 overflow-x-auto scroll-px-4 px-4 pb-6 sm:gap-4">
        {items.map((p) => <li key={p.id} className="w-[46vw] max-w-[256px] shrink-0 snap-start sm:w-[calc((min(100vw,1400px)-32px-64px)/5)] sm:min-w-[214px]"><ProductCard p={p} shelf={name} /></li>)}
      </ul>
      {!head && <div className="flex justify-end">{arrows}</div>}
    </>
  );
}

/** A row of products that scrolls with touch, keyboard, trackpad or the arrows. */
export function Shelf({ title, sub, href, items }: { title: string; sub?: string; href?: string; items: Card[] }) {
  if (!items.length) return null;
  return (
    <section className="reveal py-8 sm:py-10"><div className="wrap">
      <Strip items={items} name={title} head={<><div className="min-w-0 flex-1"><h2 className="text-[1.375rem] sm:text-[1.625rem]">{title}</h2>{sub && <p className="mt-1.5 max-w-2xl text-muted">{sub}</p>}</div>{href && <Link href={href} className="link shrink-0 pb-1">View all</Link>}</>} />
    </div></section>
  );
}

/** Used in ids, which cannot hold spaces. */
const slug = (s: string) => s.toLowerCase().replace(/\W+/g, "-");

/** Several shelves in the space of one. The line under the tab slides to your choice. */
export function TabbedShelf({ tabs }: { tabs: { title: string; href: string; items: Card[] }[] }) {
  const live = tabs.filter((x) => x.items.length), [at, setAt] = useState(""), tab = live.find((x) => slug(x.title) === at) ?? live[0];
  if (!tab) return null;
  return (
    <section aria-label="Products to look at" className="reveal py-8 sm:py-10"><div className="wrap">
      <Tabs.Root value={slug(tab.title)} onValueChange={setAt}>
        <div className="mb-5 flex items-end gap-4 border-b">
          <Tabs.List aria-label="Choose a list" className="no-bar -mb-px flex min-w-0 flex-1 gap-5 overflow-x-auto sm:gap-8">
            {live.map((x) => <Tabs.Trigger key={x.title} value={slug(x.title)} className="display relative shrink-0 pb-3 pt-1 text-lg text-muted transition-colors hover:text-ink data-[state=active]:text-ink sm:text-[1.5rem]">{x.title}{x.title === tab.title && <m.span layoutId="shelf-line" className="absolute inset-x-0 bottom-0 h-[3px] rounded-t-sm bg-brand dark:bg-link" transition={{ type: "spring", stiffness: 480, damping: 40 }} aria-hidden />}</Tabs.Trigger>)}
          </Tabs.List>
          <Link href={tab.href} className="link shrink-0 pb-3.5">View all</Link>
        </div>
        {live.map((x) => <Tabs.Content key={x.title} value={slug(x.title)} tabIndex={-1} className="outline-none"><m.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}><Strip items={x.items} name={x.title} /></m.div></Tabs.Content>)}
      </Tabs.Root>
    </div></section>
  );
}
