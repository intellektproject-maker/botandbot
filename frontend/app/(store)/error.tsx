"use client";
import { Empty } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { Robot } from "@/components/shop/robot";

export default function StoreError({ reset }: { error: Error; reset: () => void }) {
  return <Empty as="h1" title="We could not load this page" art={<Robot pose="repair" stand="screwdriver" />} action={<Button onClick={() => reset()}>Try again</Button>}>Your cart is safe. Please try again in a moment.</Empty>;
}
