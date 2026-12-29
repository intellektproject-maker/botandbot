"use client";
import NumberFlow from "@number-flow/react";

/** A rupee amount whose digits roll to the new value. Screen readers get the plain number. */
export function Rupees({ value, className }: { value: string | number; className?: string }) {
  const n = Math.round(Number(value) * 100) / 100, d = Number.isInteger(n) ? 0 : 2;
  return <NumberFlow value={n} locales="en-IN" format={{ style: "currency", currency: "INR", minimumFractionDigits: d, maximumFractionDigits: d }} className={className} transformTiming={{ duration: 450, easing: "cubic-bezier(.2,.9,.25,1)" }} willChange />;
}
