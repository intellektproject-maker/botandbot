import Link from "next/link";
import { ProductArt } from "@/components/art";
import { SearchBox } from "@/components/shop/search-box";
import { Empty } from "@/components/ui/bits";
import { buttonStyles } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="wrap max-w-2xl py-6">
      <Empty title="We could not find this page" art={<ProductArt name="screwdriver" />}>The link may be old, or the product may no longer be sold. Search for the part you need instead.</Empty>
      <SearchBox className="-mt-6" />
      <div className="flex flex-wrap justify-center gap-3 pb-10 pt-6"><Link href="/products" className={buttonStyles()}>Browse all parts</Link><Link href="/" className={buttonStyles({ variant: "outline" })}>Go to the home page</Link></div>
    </div>
  );
}
