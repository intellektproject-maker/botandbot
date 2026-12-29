"use client";
import { ChevronLeft, ChevronRight, Expand } from "lucide-react";
import Image from "next/image";
import { useRef, useState, ViewTransition } from "react";
import { Overlay } from "@/components/ui/overlay";
import { cn } from "@/lib/format";
import type { Product } from "@/lib/types";
import { Picture } from "./bits";

/** Point to zoom with a mouse, tap for full screen, arrow keys to move between photos. */
export function Gallery({ p }: { p: Product }) {
  const [at, setAt] = useState(0), [full, setFull] = useState(false), lens = useRef<HTMLDivElement>(null), many = p.images.length > 1, img = p.images[at];
  const zoom = (e: React.PointerEvent) => { const el = lens.current; if (!el || e.pointerType !== "mouse") return; const r = e.currentTarget.getBoundingClientRect(); el.style.transformOrigin = `${((e.clientX - r.left) / r.width) * 100}% ${((e.clientY - r.top) / r.height) * 100}%`; el.style.transform = "scale(2)"; };
  const step = (d: number) => setAt((n) => (n + d + p.images.length) % p.images.length);
  return (
    <div onKeyDown={(e) => { if (many && e.key === "ArrowRight") step(1); if (many && e.key === "ArrowLeft") step(-1); }}>
      <div className="panel group relative overflow-hidden">
        <button type="button" onClick={() => setFull(true)} onPointerMove={zoom} onPointerLeave={() => { if (lens.current) lens.current.style.transform = ""; }} aria-label="Open the picture full screen" className="block w-full cursor-zoom-in">
          <ViewTransition name={`product-${p.id}`} share="auto" default="none"><div ref={lens} className="transition-transform duration-200"><Picture key={at} image={img?.url ?? null} alt={img?.alt ?? p.name} art={p.art} priority sizes="(min-width:1024px) 600px, 100vw" className="card aspect-square rounded-xl" /></div></ViewTransition>
        </button>
        <span className="pointer-events-none absolute bottom-3 right-3 grid size-10 place-items-center rounded-full bg-bg/90 shadow-sm" aria-hidden><Expand className="size-4.5" /></span>
        {many && <><button type="button" onClick={() => step(-1)} aria-label="Previous picture" className="absolute left-3 top-1/2 grid size-11 -translate-y-1/2 place-items-center rounded-full bg-bg/90"><ChevronLeft className="size-5" /></button><button type="button" onClick={() => step(1)} aria-label="Next picture" className="absolute right-3 top-1/2 grid size-11 -translate-y-1/2 place-items-center rounded-full bg-bg/90"><ChevronRight className="size-5" /></button></>}
      </div>
      {many && <ul className="no-bar mt-3 flex gap-2.5 overflow-x-auto p-1">{p.images.map((x, i) => <li key={x.url}><button type="button" aria-label={`Picture ${i + 1}`} aria-current={i === at} onClick={() => setAt(i)} className={cn("relative block size-18 overflow-hidden rounded-md bg-tile ring-2 ring-transparent transition", i === at && "ring-brand")}><Image src={x.url} alt="" fill sizes="72px" className="object-contain p-1.5" /></button></li>)}</ul>}
      {p.images.length === 0 && <p className="mt-3 text-center text-sm text-muted">Studio illustration. The item you receive may look different.</p>}
      <Overlay open={full} onOpenChange={setFull} title={p.name} className="h-dvh max-h-dvh sm:h-[92dvh] sm:max-h-[92dvh] sm:w-[92vw]"><div className="relative h-[78dvh]"><Picture image={img?.url ?? null} alt={img?.alt ?? p.name} art={p.art} sizes="92vw" className="h-full" /></div></Overlay>
    </div>
  );
}
