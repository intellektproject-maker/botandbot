import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export const cn = (...x: ClassValue[]) => twMerge(clsx(x));

const whole = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });
const paise = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", minimumFractionDigits: 2 });

/** Indian grouping, and paise only when there are some: ₹1,24,999 and ₹62.10. */
export function inr(v: string | number | null | undefined) {
  const n = Number(v ?? 0);
  return Number.isInteger(Math.round(n * 100) / 100) ? whole.format(n) : paise.format(n);
}
/** 18.00 → 18, 2.50 → 2.5 */
export const pct = (v: string | number) => String(Number(v));

const opts: Intl.DateTimeFormatOptions = { timeZone: "Asia/Kolkata", day: "numeric", month: "short", year: "numeric" };
export const day = (v: string) => new Intl.DateTimeFormat("en-IN", opts).format(new Date(v));
export const dayTime = (v: string) => new Intl.DateTimeFormat("en-IN", { ...opts, year: undefined, hour: "numeric", minute: "2-digit" }).format(new Date(v));
export const plural = (n: number, one: string, many = one + "s") => `${n.toLocaleString("en-IN")} ${n === 1 ? one : many}`;
/** Safe to place inside a <script type="application/ld+json">. */
export const jsonLd = (v: unknown) => JSON.stringify(v).replace(/</g, "\\u003c");
/** Only same-site paths may be used as a "go back to" address after sign-in. */
export const safeNext = (v: string | null | undefined, fallback = "/account") => (v && /^\/(?![/\\])[\w\-./?=&%]*$/.test(v) ? v : fallback);
export const titleCase = (s: string) => s.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
