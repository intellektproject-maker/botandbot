import Link from "next/link";
import { ProductArt } from "@/components/art";
import { Empty } from "@/components/ui/bits";
import { buttonStyles } from "@/components/ui/button";

export default function NotFound() {
  return <Empty title="This page has rolled off the track" art={<ProductArt name="robot" />} action={<><Link href="/products" className={buttonStyles()}>Browse all parts</Link><Link href="/" className={buttonStyles({ variant: "outline" })}>Go home</Link></>}>The link may be old, or the product may no longer be sold.</Empty>;
}
