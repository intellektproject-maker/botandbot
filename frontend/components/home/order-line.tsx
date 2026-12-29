"use client";
import { Pause, Play } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/format";

/** A line drawing of what happens after someone orders. One clock drives everything, so the parts, the arm, the boxes and the van always agree.
 *  Two parts travel at once, half a loop apart. The blue one is the one the captions follow. */
const LOOP = 12, FLOOR = 412, BELT = 296, BENCH = 372, SHOULDER = { x: 300, y: 312 }, STARTS = [0.25, 1.95, 5.15, 9.3];
const STEPS = [
  { name: "Pick", line: "Taken from its own bin", tag: "By product code", text: "We take each part from its bin by its product code.", x: 118, y: 168 },
  { name: "Check", line: "Compared with your order", tag: "Right part, right count", text: "We compare the part and the quantity with your order.", x: 552, y: 196 },
  { name: "Pack", line: "Packed and sealed", tag: "GST invoice ready", text: "The parts are packed and sealed, and the GST invoice is ready.", x: 962, y: 214 },
  { name: "Deliver", line: "On its way to you", tag: "Tracking by email", text: "The courier takes the parcel, and you get the tracking number by email.", x: 1262, y: 258 },
] as const;

const mod = (a: number, b: number) => ((a % b) + b) % b, clamp = (v: number) => Math.min(1, Math.max(0, v));
const ease = (v: number) => { const c = clamp(v); return c * c * (3 - 2 * c); }, part = (t: number, a: number, b: number) => ease((t - a) / (b - a)), mix = (a: number, b: number, v: number) => a + (b - a) * v;
const n = (v: number) => v.toFixed(1), n2 = (v: number) => v.toFixed(2), at = (x: number, y: number, more = "") => `translate(${n(x)} ${n(y)})${more}`;

/** The outline of an arm segment between two joints, seen from the side. */
function limb(ax: number, ay: number, bx: number, by: number, a: number, b: number) {
  const g = Math.atan2(by - ay, bx - ax), px = Math.sin(g), py = -Math.cos(g);
  return `M${n(ax + px * a)} ${n(ay + py * a)}L${n(bx + px * b)} ${n(by + py * b)}A${b} ${b} 0 0 1 ${n(bx - px * b)} ${n(by - py * b)}L${n(ax - px * a)} ${n(ay - py * a)}A${a} ${a} 0 0 1 ${n(ax + px * a)} ${n(ay + py * a)}Z`;
}

/** Where the hand is, `a` seconds into a pick. The arm turns on its base, so in the drawing it gets short and long again. */
function arm(t: number) {
  const a = mod(t, 6), next = a > 3 ? 1 : 0, bin = (Math.floor(mod(t, LOOP) / 6) + next) % 2 ? { r: 134, y: 191 } : { r: 98, y: 249 }, drop = { r: 118, y: BELT - 47 }, high = 172;
  const out = part(a, 0.7, 1.45), back = part(a, 2.3, 3.4), turn = out - back, r = mix(bin.r, drop.r, turn);
  const y = a < 1.45 ? mix(bin.y, high, part(a, 0.3, 0.75)) : a < 2.3 ? mix(mix(high, drop.y, part(a, 1.4, 1.78)), high, part(a, 1.95, 2.35)) : mix(high, bin.y, part(a, 5.2, 5.85));
  const grip = a < 1.8 ? 1 : 1 - part(a, 1.8, 1.95) + part(a, 5.85, 6), swing = Math.cos(Math.PI * (1 - turn));
  const h = SHOULDER.y - y, d = Math.hypot(r, h), up = Math.atan2(h, r) + Math.acos(clamp((112 ** 2 + d * d - 108 ** 2) / (2 * 112 * d)));
  return { x: SHOULDER.x + r * swing, y, ex: SHOULDER.x + Math.cos(up) * 112 * swing, ey: SHOULDER.y - Math.sin(up) * 112, grip };
}

/** Everything that moves, as SVG attributes, for one moment. The server draws one of these too, so the picture is there before any script. */
function frame(t: number) {
  const out: Record<string, Record<string, string>> = {}, hand = arm(t); let beam = 0, tick = 0, press = 0;
  out.lower = { d: limb(SHOULDER.x, SHOULDER.y, hand.ex, hand.ey, 17, 13) }; out.upper = { d: limb(hand.ex, hand.ey, hand.x, hand.y, 12, 8) };
  out.elbow = { transform: at(hand.ex, hand.ey) }; out.wrist = { transform: at(hand.x, hand.y) };
  out.left = { transform: at(-mix(22, 17, hand.grip), 0) }; out.right = { transform: at(mix(22, 17, hand.grip), 0) };
  for (const k of [0, 1]) {
    const s = mod(t - k * 6, LOOP), ride = 415 + (s - 1.8) * 91.7, fall = clamp((s - 6) / 0.38);
    const x = s < 1.8 ? hand.x : s < 6 ? ride : mix(800, 846, fall), y = s < 1.8 ? hand.y + 47 : s < 6 ? BELT : BELT + fall * fall * 72;
    out[`item${k}`] = { transform: at(x, y, s > 6 ? ` rotate(${n(fall * 24)})` : ""), opacity: s < 6.45 ? "1" : "0" };
    const bx = s < 8.1 ? mix(846, 962, part(s, 6.9, 8.1)) : mix(962, 1236, clamp((s - 9) / 2.8)), here = s > 5.1 && s < 11.85, fold = part(s, 6.45, 6.9);
    out[`box${k}`] = { transform: at(bx, BENCH, ` scale(1 ${n2(Math.max(0.05, part(s, 5.1, 5.6)))})`), opacity: here ? "1" : "0" };
    out[`flapA${k}`] = { transform: `translate(-39 -58) rotate(${n(mix(-128, 0, fold))})` }; out[`flapB${k}`] = { transform: `translate(39 -58) rotate(${n(mix(128, 0, fold))})` };
    out[`label${k}`] = { opacity: s > 8.55 ? "1" : "0" };
    beam = Math.max(beam, part(s, 2.9, 3.05) - part(s, 3.65, 3.8)); tick = Math.max(tick, part(s, 3.6, 3.85) - part(s, 5.3, 5.6)); press = Math.max(press, part(s, 8.12, 8.45) - part(s, 8.7, 9));
  }
  const g = mod(t, LOOP), away = part(g, 6.7, 8.4) * (g < 8.5 ? 1 : 0) + (g >= 8.5 ? 1 - part(g, 8.7, 10.7) : 0);
  out.beam = { opacity: n2(beam) }; out.tick = { "stroke-dashoffset": n(34 * (1 - tick)), opacity: tick > 0.03 ? "1" : "0" }; out.press = { transform: at(0, press * 46) };
  out.belt = { "stroke-dashoffset": n(-mod(t * 91.7, 22)) };
  out.van = { transform: at(away * 340, 0) }; for (const w of ["wheelA", "wheelB"]) out[w] = { transform: `rotate(${n(away * 975)})` };
  out.door = { transform: `translate(1176 268) rotate(${n(mix(0, 100, part(g, 10.7, 11.1) + (g < 8 ? 1 - part(g, 6.1, 6.6) : 0)))})` };
  return out;
}

const FIRST = frame(2.6), dim = "opacity-40";
const Leg = ({ x, top }: { x: number; top: number }) => <><path d={`M${x - 7} ${top}V${FLOOR - 7}M${x + 7} ${top}V${FLOOR - 7}`} /><path d={`M${x - 15} ${FLOOR}l4-7h22l4 7z`} /></>;
/** An ultrasonic sensor and a small board: things the store really sells. The origin is the middle of the base. */
const Part = ({ k }: { k: number }) => k === 0
  ? <><rect x="-25" y="-15" width="50" height="13" rx="1.5" /><circle cx="-13" cy="-9" r="8.5" className="fill-[#0a1322]" /><circle cx="13" cy="-9" r="8.5" className="fill-[#0a1322]" /><circle cx="-13" cy="-9" r="4.5" /><circle cx="13" cy="-9" r="4.5" /><path d="M-6-2v2M-2-2v2M2-2v2M6-2v2" /></>
  : <><rect x="-25" y="-18" width="50" height="17" rx="2" className="fill-[#0a1322]" /><rect x="-29" y="-15" width="10" height="7" /><rect x="-4" y="-12" width="17" height="6" /><path d="M-14-15.500h34M-10-3.500h30" strokeDasharray="2 2.500" /></>;

export function OrderLine() {
  const [step, setStep] = useState(1), [run, setRun] = useState(true), root = useRef<HTMLDivElement>(null), clock = useRef(2.6), seen = useRef(false);
  const draw = useRef<(t: number) => void>(() => {});
  useEffect(() => {
    const parts = [...root.current!.querySelectorAll<SVGElement>("[data-m]")];
    draw.current = (t) => { const f = frame(t); for (const p of parts) for (const [k, v] of Object.entries(f[p.dataset.m!])) p.setAttribute(k, v); const g = mod(t, LOOP); setStep(g < STARTS[1] || g > 11.9 ? 0 : g < STARTS[2] ? 1 : g < STARTS[3] ? 2 : 3); };
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) setRun(false);
    const eye = new IntersectionObserver(([e]) => { seen.current = e.isIntersecting; }, { rootMargin: "80px" });
    eye.observe(root.current!); return () => eye.disconnect();
  }, []);
  useEffect(() => {
    if (!run) return;
    let id = 0, last = 0;
    const loop = (now: number) => { if (seen.current && last) { clock.current += Math.min(0.05, (now - last) / 1000); draw.current(clock.current); } last = now; id = requestAnimationFrame(loop); };
    id = requestAnimationFrame(loop); return () => cancelAnimationFrame(id);
  }, [run]);
  const show = (i: number) => { clock.current = STARTS[i] + (run ? 0.05 : [0.9, 1.35, 3.35, 1.2][i]); draw.current(clock.current); };
  const mv = (name: string) => ({ "data-m": name, ...Object.fromEntries(Object.entries(FIRST[name]).map(([k, v]) => [k === "stroke-dashoffset" ? "strokeDashoffset" : k, v])) });
  const zone = (i: number) => cn("transition-colors duration-500", step === i ? "text-[#74a4ff]" : "text-white/85"), lead = (k: number) => (k === 0 ? "text-[#74a4ff]" : "text-white/85"), solid = "fill-[#0a1322]";
  return (
    <section aria-labelledby="order-line" className="my-6 overflow-hidden bg-[#0a1322] text-white sm:my-8">
      <div className="wrap pt-8 sm:pt-11">
        <div className="flex items-start justify-between gap-4"><div><h2 id="order-line" className="text-2xl sm:text-[1.875rem]">From our shelf to your door</h2><p className="mt-2 max-w-xl text-white/75">What happens after you order. Choose a step to jump to it.</p></div>
          <button type="button" onClick={() => setRun((v) => !v)} aria-label={run ? "Pause the drawing" : "Play the drawing"} className="grid size-9 shrink-0 place-items-center rounded-md border border-white/25 bg-white/5 transition hover:bg-white/15">{run ? <Pause className="size-4" /> : <Play className="size-4" />}</button></div>
        <ol className="mt-6 grid grid-cols-4 border-t border-white/20 lg:border-0">
          {STEPS.map((s, i) => <li key={s.name} className="lg:border-l lg:border-dashed lg:border-white/25 lg:first:border-0"><button type="button" onClick={() => show(i)} aria-current={step === i ? "step" : undefined} className={cn("-mt-px flex min-h-11 w-full items-center gap-1.5 border-t-2 text-left text-sm transition-colors sm:gap-2.5 sm:text-base lg:mt-0 lg:border-t-0 lg:pl-4", i === 0 && "lg:pl-0", step === i ? "border-[#74a4ff] text-white" : "border-transparent text-white/65 hover:text-white")}>
            <span className="num max-sm:hidden">0{i + 1}</span><span aria-hidden className={cn("size-1.5 max-sm:hidden", step === i ? "bg-[#74a4ff]" : "bg-white/40")} />{s.name}<span className="sr-only">. {s.text}</span></button></li>)}
        </ol>
      </div>
      <div ref={root} aria-hidden className="wrap pb-6 sm:pb-9"><div className="overflow-hidden"><div style={{ "--at": step } as React.CSSProperties} className="relative w-[400%] transition-transform duration-700 ease-snap [transform:translateX(calc(var(--at)*-25%))] sm:w-[200%] sm:[transform:translateX(calc(min(var(--at),2)*-25%))] lg:w-full lg:[transform:none]">
        <svg viewBox="0 40 1440 384" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" className="block w-full">
          <path d="M360 40V424M720 40V424M1080 40V424" strokeDasharray="7 8" strokeWidth="1.2" className="text-white/25 max-lg:hidden" />
          <path d={`M0 ${FLOOR}H1440`} className="text-white/20" />

          <g className={zone(0)}>
            <g className={dim}><path d="M52 180V412M40 180h110M52 246l70-52M52 330l96-70M52 404l130-90" /></g>
            <path d="M28 172V412M36 172V412M22 412h20M196 330V412M204 330V412M190 412h20M28 172h108" />
            {[[166, 238, 0], [202, 296, 0], [238, 354, 0]].map(([x, y]) => <g key={y}><path d={`M36 ${y - 16}L${x} ${y}v7L36 ${y - 9}`} />{[0, 1, 2].map((b) => { const w = 40, bx = x - 4 - w - b * (w + 4), by = y - (x - bx - w) * 0.12; return bx > 34 && <g key={b} transform={`translate(${bx} ${n(by - 1)}) rotate(6.800)`}><path d="M0-22L4 0h32l5-16" className={solid} /><path d="M6-8h12" className={dim} /><path d="M6-20l5-7 7 5 6-7 7 8" className={dim} /></g>; })}</g>)}
            <g className={solid}><path d="M268 412l9-26h46l9 26z" /><rect x="272" y="372" width="56" height="14" rx="3" /><path d="M280 372c0-34 6-44 20-44s20 10 20 44z" /></g><path d="M290 372v-20M310 372v-20" className={dim} />
            <path {...mv("lower")} className={solid} /><path {...mv("upper")} className={solid} /><circle cx={SHOULDER.x} cy={SHOULDER.y} r="17" className={solid} /><circle cx={SHOULDER.x} cy={SHOULDER.y} r="6" />
            <g {...mv("elbow")}><circle r="13" className={solid} /><circle r="4.5" /></g>
          </g>

          <g className={zone(1)}>
            <Leg x={440} top={320} /><Leg x={700} top={320} />
            <rect x="372" y={BELT} width="440" height="24" rx="12" className={solid} /><circle cx="384" cy={BELT + 12} r="7" /><circle cx="800" cy={BELT + 12} r="7" /><circle cx="384" cy={BELT + 12} r="1.500" /><circle cx="800" cy={BELT + 12} r="1.500" />
            {[430, 476, 522, 568, 614, 660, 706, 752].map((x) => <circle key={x} cx={x} cy={BELT + 12} r="3" className={dim} />)}<path {...mv("belt")} d={`M384 ${BELT + 4.5}H800`} strokeDasharray="2 20" className={dim} />
            <g className={dim}><path d="M524 210V286M536 210V286" /></g><path d="M504 412V206a10 10 0 0 1 10-10h84a10 10 0 0 1 10 10V412M514 412V214a6 6 0 0 1 6-6h72a6 6 0 0 1 6 6V412M498 412h22M592 412h22" />
            <g className={solid}><rect x="534" y="208" width="42" height="24" rx="3" /><path d="M544 232h22l-3 9h-16z" /></g><circle cx="555" cy="220" r="5" />
            <g {...mv("beam")}><path d={`M549 243L520 ${BELT}H590L561 243z`} className="fill-[#74a4ff]/20" stroke="none" /><path d={`M549 243L520 ${BELT}M561 243L590 ${BELT}`} strokeDasharray="4 5" /></g>
            <path d="M608 236h22" /><rect x="630" y="204" width="72" height="54" rx="4" className={solid} /><path d="M640 218h22M640 231h16M640 244h20" className={dim} /><path {...mv("tick")} d="M670 232l8 8 15-18" strokeWidth="2.600" strokeDasharray="34" className="text-[#5fdba6]" />
          </g>

          {[1, 0].map((k) => <g key={k} {...mv(`item${k}`)} className={lead(k)}><Part k={k} /></g>)}
          <g className={zone(0)}><g {...mv("wrist")}><circle r="8" className={solid} /><path d="M-6 7v9H6V7M-24 16H24v7H-24z" className={solid} /><g {...mv("left")}><path d="M-5 23v14l4 8h5V23z" className={solid} /></g><g {...mv("right")}><path d="M5 23v14l-4 8h-5V23z" className={solid} /></g></g></g>

          <g className={zone(2)}>
            <Leg x={846} top={390} /><Leg x={1130} top={390} /><path d="M812 296q16 2 20 18" className={dim} />
            <rect x="796" y={BENCH} width="376" height="18" rx="4" className={solid} />{Array.from({ length: 16 }, (_, i) => <circle key={i} cx={811 + i * 23} cy={BENCH + 9} r="5.500" />)}
            <g className={dim}><path d="M918 236V372M1006 236V372" /></g><path d="M898 412V222a8 8 0 0 1 8-8h112a8 8 0 0 1 8 8V412M910 412V226h104V412M892 412h24M1008 412h24" />
          </g>
          {[1, 0].map((k) => <g key={k} {...mv(`box${k}`)} className={lead(k)}><rect x="-39" y="-58" width="78" height="58" className={solid} /><path d="M-39-46h78" className={dim} /><path {...mv(`flapA${k}`)} d="M0 0h38" /><path {...mv(`flapB${k}`)} d="M0 0h-38" />
            <g {...mv(`label${k}`)}><path d="M-6-58v14h12v-14" /><rect x="-30" y="-36" width="30" height="24" rx="1.500" /><path d="M-25-30h12M-25-25h18M-25-17v-3M-22-17v-3M-19-17v-3M-15-17v-3M-12-17v-3M-8-17v-3" /></g></g>)}
          <g className={zone(2)}><g {...mv("press")}><path d="M954 226v30M970 226v30" /><path d="M930 256h64v10h-64z" className={solid} /></g><rect x="940" y="204" width="44" height="26" rx="3" className={solid} /><circle cx="951" cy="217" r="2.500" /><path d="M960 217h16" /></g>

          <g className={zone(3)}>
            <g className={dim}><path d="M1100 412V300h34v112M1108 312h6M1120 312h6M1108 328h6M1120 328h6M1108 344h6M1120 344h6M1338 412v-92l30-26 30 26v92M1360 412v-34h16v34M1352 336h12M1376 336h12M1410 412v-58M1410 354c-16 0-20-14-14-24s22-10 28 0 2 24-14 24z" /></g>
            <g {...mv("van")}>
              <path {...mv("door")} d="M0 0V104" strokeWidth="2.600" />
              <path d="M1176 390V270a6 6 0 0 1 6-6h136a10 10 0 0 1 9 5l24 47 34 10a12 12 0 0 1 9 11v53z" className={solid} />
              <path d="M1176 376h122M1310 264v126M1320 280h4l19 38h-23zM1320 332h10M1394 350h-8v12h8" /><path d="M1190 284h92M1190 296h60" className={dim} />
              <g transform="translate(1238 336)"><circle r="17" /><circle r="6" /><path d="M-17 0v-24" /></g>
              {[["wheelA", 1216], ["wheelB", 1352]].map(([w, x]) => <g key={w} transform={`translate(${x} 392)`}><circle r="20" className={solid} /><g {...mv(String(w))}><circle r="11" /><path d="M0-11V-4M0 11V4M-11 0H-4M11 0H4" /></g><circle r="3" /></g>)}
            </g>
          </g>
          {STEPS.map((s, i) => <path key={s.name} d={`M${s.x} 92V${s.y}`} strokeWidth="1.500" className={cn("text-[#74a4ff] transition-opacity duration-500", step === i ? "opacity-100" : "opacity-0")} />)}
        </svg>
        {STEPS.map((s, i) => <p key={s.name} style={{ left: `${(s.x / 1440) * 100}%` }} className={cn("absolute top-2 transition-opacity duration-500 max-sm:-translate-x-1/2 max-sm:text-center", step === i ? "opacity-100" : "opacity-0")}><span className="block whitespace-nowrap text-sm text-[#a9c6ff] sm:text-base">{s.line}</span><span className="mt-1 inline-block whitespace-nowrap bg-[#1452f0] px-2 py-0.5 text-sm font-medium text-white">{s.tag}</span></p>)}
      </div></div></div>
    </section>
  );
}
