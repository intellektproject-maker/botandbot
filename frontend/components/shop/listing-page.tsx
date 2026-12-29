import Image from "next/image";
import { getStore } from "@/lib/server";
import { Suspense } from "react";
import { Crumbs, Heading } from "@/components/ui/bits";
import { listing, type Search } from "@/lib/listing";
import { ListingView } from "./listing";

export async function ListingPage({ title, sub, searchParams, fixed, crumbs, emptyText, picture: given, header, children }: { picture?: string | null; header?: string; title: string; sub?: string; searchParams: Search; fixed: Record<string, string>; crumbs?: { name: string; href?: string }[]; emptyText?: string; children?: React.ReactNode }) {
  const [data, store] = await Promise.all([listing(searchParams, fixed), getStore()]), picture = (header && store.artwork.pictures[header]) || given;
  return (
    <div className="wrap pb-10">
      <Crumbs items={crumbs ?? [{ name: title }]} />
      {picture ? (
        <div className="mb-6 grid items-stretch overflow-hidden rounded-lg bg-surface sm:grid-cols-[minmax(0,1fr)_min(48%,30rem)]">
          <div className="flex flex-col justify-center px-5 py-7 sm:px-9 sm:py-10"><h1 className="text-[1.75rem] sm:text-[1.875rem] lg:text-[2.5rem]">{title}</h1>{sub && <p className="mt-2 max-w-lg text-muted sm:text-lg">{sub}</p>}</div>
          <div className="relative hidden min-h-44 sm:block lg:min-h-60"><Image src={picture} alt="" fill loading="eager" fetchPriority="high" sizes="(min-width:1000px) 480px, 48vw" className="object-cover" /></div>
        </div>
      ) : <Heading as="h1" title={title} sub={sub} />}
      {children}
      <Suspense><ListingView data={data} fixed={Object.keys(fixed).filter((k) => k !== "sort")} emptyText={emptyText} /></Suspense>
    </div>
  );
}
