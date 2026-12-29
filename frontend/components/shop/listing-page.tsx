import { Suspense } from "react";
import { Crumbs, Heading } from "@/components/ui/bits";
import { listing, type Search } from "@/lib/listing";
import { ListingView } from "./listing";

export async function ListingPage({ title, sub, searchParams, fixed, crumbs, emptyText, children }: { title: string; sub?: string; searchParams: Search; fixed: Record<string, string>; crumbs?: { name: string; href?: string }[]; emptyText?: string; children?: React.ReactNode }) {
  const data = await listing(searchParams, fixed);
  return (
    <div className="wrap pb-10">
      <Crumbs items={crumbs ?? [{ name: title }]} />
      <Heading as="h1" title={title} sub={sub} />
      {children}
      <Suspense><ListingView data={data} fixed={Object.keys(fixed).filter((k) => k !== "sort")} emptyText={emptyText} /></Suspense>
    </div>
  );
}
