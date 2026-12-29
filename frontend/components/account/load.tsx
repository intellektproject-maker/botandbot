"use client";
import { Notice, Skeleton } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import type { useLoad } from "./use-load";

export function Load<T>({ q, children }: { q: ReturnType<typeof useLoad<T>>; children: (d: T) => React.ReactNode }) {
  if (q.error && !q.data) return <Notice tone="bad">{q.error} <Button size="sm" variant="outline" className="mt-2" onClick={q.reload}>Try again</Button></Notice>;
  if (!q.data) return <div className="space-y-3">{[1, 2, 3].map((x) => <Skeleton key={x} className="h-20 rounded-lg" />)}</div>;
  return <>{children(q.data)}</>;
}
export const Title = ({ children, action }: { children: React.ReactNode; action?: React.ReactNode }) => <div className="mb-6 flex flex-wrap items-center justify-between gap-3"><h1 className="text-2xl sm:text-3xl">{children}</h1>{action}</div>;
