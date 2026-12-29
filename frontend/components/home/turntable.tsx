"use client";
import { MoveHorizontal } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/format";

const FRAMES = 36, src = (i: number) => `/studio/spin/${String(i).padStart(2, "0")}.webp`;

/** Drag, swipe or use the arrow keys to walk around the robot. The frames load once the section is near the screen. */
export function Turntable({ alt, className }: { alt: string; className?: string }) {
  const box = useRef<HTMLDivElement>(null), canvas = useRef<HTMLCanvasElement>(null), img = useRef<HTMLImageElement[]>([]), at = useRef(0), drag = useRef<{ x: number; from: number } | null>(null), touched = useRef(false);
  const [ready, setReady] = useState(false), [frame, setFrame] = useState(0);
  const draw = (v: number) => {
    at.current = ((v % FRAMES) + FRAMES) % FRAMES;
    const i = Math.floor(at.current), c = canvas.current, m = img.current[i];
    if (c && m?.complete) { const g = c.getContext("2d")!; g.clearRect(0, 0, c.width, c.height); g.drawImage(m, 0, 0, c.width, c.height); }
    setFrame(i);
  };
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    let raf = 0, live = true, visible = false, last = 0;
    const slow = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const spin = (t: number) => { if (!live) return; if (visible && !touched.current && !slow) { draw(at.current + Math.min(60, t - last) * 0.0045); raf = requestAnimationFrame(spin); } last = t; };
    const io = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
      if (visible && !img.current.length) {
        img.current = Array.from({ length: FRAMES }, (_, i) => { const m = new Image(); m.src = src(i); return m; });
        Promise.all(img.current.map((m) => m.decode().catch(() => {}))).then(() => { if (!live) return; setReady(true); draw(0); last = performance.now(); raf = requestAnimationFrame(spin); });
      } else if (visible && img.current.length) { cancelAnimationFrame(raf); last = performance.now(); raf = requestAnimationFrame(spin); }
    }, { rootMargin: "200px" });
    io.observe(el);
    return () => { live = false; io.disconnect(); cancelAnimationFrame(raf); };
  }, []);
  const turn = (d: number) => { touched.current = true; draw(at.current + d); };
  return (
    <div ref={box} role="slider" tabIndex={0} aria-label={`${alt}. Turn it around`} aria-valuemin={0} aria-valuemax={350} aria-valuenow={frame * 10} aria-valuetext={`${frame * 10} degrees`}
      onKeyDown={(e) => { if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); turn(e.key === "ArrowRight" ? 1 : -1); } }}
      onPointerDown={(e) => { touched.current = true; drag.current = { x: e.clientX, from: at.current }; e.currentTarget.setPointerCapture(e.pointerId); }}
      onPointerMove={(e) => { if (drag.current) draw(drag.current.from + (e.clientX - drag.current.x) / 13); }} onPointerUp={() => { drag.current = null; }} onPointerCancel={() => { drag.current = null; }}
      className={cn("relative cursor-grab touch-pan-y select-none active:cursor-grabbing", className)}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={src(0)} alt="" width={840} height={600} loading="lazy" draggable={false} className={cn("h-auto w-full", ready && "invisible")} />
      <canvas ref={canvas} width={840} height={600} aria-hidden className={cn("absolute inset-0 size-full", !ready && "hidden")} />
      <span className="pointer-events-none absolute bottom-2 left-1/2 inline-flex -translate-x-1/2 items-center gap-2 rounded-md bg-bg/85 px-3 py-1.5 text-sm font-medium text-muted backdrop-blur"><MoveHorizontal className="size-4" aria-hidden />Drag to turn</span>
    </div>
  );
}
