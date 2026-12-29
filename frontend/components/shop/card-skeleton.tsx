import { Skeleton } from "@/components/ui/bits";

/** The shape of a listing page while its products load. */
export function ListingSkeleton() {
  return (
    <div className="wrap pb-10 pt-6" role="status"><span className="sr-only">Loading products</span>
      <Skeleton className="h-4 w-40" /><Skeleton className="mt-5 h-9 w-72 max-w-full" />
      <div className="mt-8 grid gap-8 lg:grid-cols-[250px_minmax(0,1fr)]">
        <div className="hidden space-y-7 lg:block">{[5, 4, 6].map((n) => <div key={n} className="space-y-3"><Skeleton className="h-5 w-28" />{Array.from({ length: n }, (_, i) => <Skeleton key={i} className="h-4 w-44" />)}</div>)}</div>
        <ul className="grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-3 xl:grid-cols-4">{Array.from({ length: 12 }, (_, i) => <li key={i} className="panel overflow-hidden"><Skeleton className="aspect-square rounded-none" /><div className="space-y-2.5 p-4"><Skeleton className="h-3 w-20" /><Skeleton className="h-4 w-full" /><Skeleton className="h-4 w-2/3" /><Skeleton className="mt-4 h-6 w-24" /><Skeleton className="h-10 w-full" /></div></li>)}</ul>
      </div>
    </div>
  );
}
