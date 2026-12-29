import Link from "next/link";
import { Button } from "@/components/ui/button";

export function Pager({ page, pages, path }: { page: number; pages: number; path: string }) {
  if (pages < 2) return null;
  const to = (n: number) => (n > 1 ? `${path}${path.includes("?") ? "&" : "?"}page=${n}` : path);
  return <nav aria-label="Pages" className="mt-10 flex items-center justify-center gap-2">{page > 1 && <Button asChild variant="outline"><Link href={to(page - 1)} rel="prev">Previous</Link></Button>}<span className="num px-3 text-muted">Page {page} of {pages}</span>{page < pages && <Button asChild variant="outline"><Link href={to(page + 1)} rel="next">Next</Link></Button>}</nav>;
}
