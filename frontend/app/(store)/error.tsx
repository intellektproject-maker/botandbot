"use client";
import { ProductArt } from "@/components/art";
import { Empty } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";

export default function StoreError({ reset }: { error: Error; reset: () => void }) {
  return <Empty title="We could not load this page" art={<ProductArt name="screwdriver" />} action={<Button onClick={() => reset()}>Try again</Button>}>Your cart is safe. Please try again in a moment.</Empty>;
}
