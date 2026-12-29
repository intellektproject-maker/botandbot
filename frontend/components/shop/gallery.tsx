"use client";
import { ChevronLeft, ChevronRight, Expand, Minus, Plus, RotateCcw } from "lucide-react";
import Image from "next/image";
import { useEffect, useRef, useState, ViewTransition } from "react";
import { studio } from "@/components/art";
import { AnimatePresence, m } from "@/components/ui/motion";
import { Overlay } from "@/components/ui/overlay";
import { cn } from "@/lib/format";
import type { Product } from "@/lib/types";
import { Picture } from "./bits";

/** Point to look closer, tap for full screen, arrow keys or swipe to move between photos. */
export function Gallery({ p }: { p: Product }) {
  const [at, setAt] = useState(0), [full, setFull] = useState(false), lens = useRef<HTMLDivElement>(null), from = useRef(0), many = p.images.length > 1, img = p.images[at];
  const zoom = (e: React.PointerEvent) => { const el = lens.current; if (!el || e.pointerType !== "mouse") return; const r = e.currentTarget.getBoundingClientRect(); el.style.transformOrigin = `${((e.clientX - r.left) / r.width) * 100}% ${((e.clientY - r.top) / r.height) * 100}%`; el.style.transform = "scale(2.1)"; };
  const step = (d: number) => setAt((n) => (n + d + p.images.length) % p.images.length);
  const arrow = "absolute top-1/2 grid size-11 -translate-y-1/2 place-items-center rounded-md border bg-bg/95 transition hover:border-ink sm:opacity-0 sm:group-hover:opacity-100 sm:focus-visible:opacity-100";
  return (
    <div className="lg:flex lg:gap-3" onKeyDown={(e) => { if (many && e.key === "ArrowRight") step(1); if (many && e.key === "ArrowLeft") step(-1); }}>
      {many && (
        <ul className="no-bar order-last mt-3 flex gap-2.5 overflow-x-auto p-1 lg:order-first lg:mt-0 lg:max-h-[620px] lg:flex-col lg:overflow-y-auto lg:p-0.5">
          {p.images.map((x, i) => <li key={x.url} className="shrink-0"><button type="button" aria-label={`Picture ${i + 1}`} aria-current={i === at} onClick={() => setAt(i)} onPointerEnter={(e) => { if (e.pointerType === "mouse") setAt(i); }} className={cn("relative block size-18 overflow-hidden rounded-md border-2 bg-tile transition", i === at ? "border-brand" : "border-line hover:border-ink/40")}><Image src={x.url} alt="" fill sizes="72px" className="object-contain p-1" /></button></li>)}
        </ul>
      )}
      <div className="min-w-0 flex-1">
        <div className="panel group relative overflow-hidden">
          <button type="button" onClick={() => setFull(true)} onPointerMove={zoom} onPointerLeave={() => { if (lens.current) lens.current.style.transform = ""; }} onPointerDown={(e) => { from.current = e.clientX; }} onPointerUp={(e) => { const d = e.clientX - from.current; if (many && e.pointerType !== "mouse" && Math.abs(d) > 44) { e.preventDefault(); step(d < 0 ? 1 : -1); } }} aria-label="Open the picture full screen" className="block w-full cursor-zoom-in touch-pan-y">
            <ViewTransition name={`product-${p.id}`} share="auto" default="none"><div ref={lens} className="transition-transform duration-200"><Picture key={at} image={img?.url ?? null} alt={img?.alt ?? p.name} art={p.art} priority sizes="(min-width:1024px) 640px, 100vw" className="aspect-square animate-fade rounded-none" /></div></ViewTransition>
          </button>
          <span className="pointer-events-none absolute bottom-3 right-3 inline-flex items-center gap-2 rounded-md border bg-bg/95 px-3 py-2 text-sm font-medium transition-opacity sm:group-hover:opacity-0" aria-hidden><Expand className="size-4" />Look closer</span>
          {many && <><button type="button" onClick={() => step(-1)} aria-label="Previous picture" className={cn(arrow, "left-3")}><ChevronLeft className="size-5" /></button><button type="button" onClick={() => step(1)} aria-label="Next picture" className={cn(arrow, "right-3")}><ChevronRight className="size-5" /></button><span className="num absolute bottom-3 left-3 rounded-md bg-bg/90 px-2 py-1 text-sm">{at + 1} of {p.images.length}</span></>}
        </div>
        {p.images.length === 0 && <p className="mt-3 text-center text-sm text-muted">Illustration. The item you receive may look different.</p>}
      </div>
      <Overlay open={full} onOpenChange={setFull} title={p.name} className="h-dvh max-h-dvh rounded-none sm:h-[94dvh] sm:max-h-[94dvh] sm:w-[94vw] sm:rounded-lg">
        <Viewer key={at} src={img?.url ?? studio(p.art)} alt={img?.alt ?? p.name} step={many ? step : undefined} />
      </Overlay>
    </div>
  );
}

/** Full-screen picture: buttons, wheel, double tap or two fingers to zoom, and drag to move around. */
function Viewer({ src, alt, step }: { src: string; alt: string; step?: (d: number) => void }) {
  const [v, setV] = useState({ z: 1, x: 0, y: 0 }), box = useRef<HTMLDivElement>(null), points = useRef(new Map<number, { x: number; y: number }>()), last = useRef<{ x: number; y: number; gap: number } | null>(null), [held, setHeld] = useState(false);
  const clamp = (z: number, x: number, y: number) => { const s = Math.min(5, Math.max(1, z)), r = box.current?.getBoundingClientRect(), mx = r ? (r.width * (s - 1)) / 2 : 0, my = r ? (r.height * (s - 1)) / 2 : 0; return { z: s, x: Math.max(-mx, Math.min(mx, x)), y: Math.max(-my, Math.min(my, y)) }; };
  const by = (f: number) => setV((o) => clamp(o.z * f, o.x * f, o.y * f));
  useEffect(() => { const el = box.current; if (!el) return; const wheel = (e: WheelEvent) => { e.preventDefault(); const f = e.deltaY < 0 ? 1.15 : 1 / 1.15; setV((o) => clamp(o.z * f, o.x * f, o.y * f)); }; el.addEventListener("wheel", wheel, { passive: false }); return () => el.removeEventListener("wheel", wheel); }, []);
  const mid = () => { const [a, b] = [...points.current.values()]; return b ? { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, gap: Math.hypot(a.x - b.x, a.y - b.y) } : { ...a, gap: 0 }; };
  const up = (e: React.PointerEvent) => { points.current.delete(e.pointerId); last.current = points.current.size ? mid() : null; setHeld(points.current.size > 0); };
  const tool = "grid size-11 place-items-center rounded-md border bg-bg transition hover:border-ink disabled:opacity-40";
  return (
    <div className="flex h-full flex-col gap-3">
      <div ref={box} className={cn("relative min-h-0 flex-1 touch-none select-none overflow-hidden rounded-lg bg-tile", v.z > 1 ? (held ? "cursor-grabbing" : "cursor-grab") : "cursor-zoom-in")}
        onDoubleClick={() => setV((o) => (o.z > 1 ? { z: 1, x: 0, y: 0 } : clamp(2.4, 0, 0)))}
        onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); points.current.set(e.pointerId, { x: e.clientX, y: e.clientY }); last.current = mid(); setHeld(true); }}
        onPointerMove={(e) => { if (!points.current.has(e.pointerId) || !last.current) return; points.current.set(e.pointerId, { x: e.clientX, y: e.clientY }); const now = mid(), was = last.current; last.current = now; const f = now.gap && was.gap ? now.gap / was.gap : 1; setV((o) => clamp(o.z * f, o.x * f + now.x - was.x, o.y * f + now.y - was.y)); }}
        onPointerUp={up} onPointerCancel={up}>
        <div className={cn("absolute inset-0", !held && "transition-transform duration-200")} style={{ transform: `translate(${v.x}px, ${v.y}px) scale(${v.z})` }}><Image src={src} alt={alt} fill sizes="(min-width:1024px) 1600px, 200vw" quality={82} draggable={false} className="object-contain p-4" /></div>
        <AnimatePresence>{v.z > 1 && <m.span initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="num absolute left-3 top-3 rounded-md bg-ink px-2.5 py-1 text-sm font-semibold text-bg">{Math.round(v.z * 100)}%</m.span>}</AnimatePresence>
      </div>
      <div className="flex items-center justify-center gap-2">
        {step && <button type="button" className={tool} onClick={() => step(-1)} aria-label="Previous picture"><ChevronLeft className="size-5" /></button>}
        <button type="button" className={tool} onClick={() => by(1 / 1.5)} disabled={v.z <= 1} aria-label="Zoom out"><Minus className="size-5" /></button>
        <button type="button" className={tool} onClick={() => setV({ z: 1, x: 0, y: 0 })} disabled={v.z <= 1} aria-label="Whole picture"><RotateCcw className="size-4.5" /></button>
        <button type="button" className={tool} onClick={() => by(1.5)} disabled={v.z >= 5} aria-label="Zoom in"><Plus className="size-5" /></button>
        {step && <button type="button" className={tool} onClick={() => step(1)} aria-label="Next picture"><ChevronRight className="size-5" /></button>}
      </div>
    </div>
  );
}
