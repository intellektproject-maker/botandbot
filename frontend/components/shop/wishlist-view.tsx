"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Empty, Notice } from "@/components/ui/bits";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import type { Card } from "@/lib/types";
import { CardSkeleton, Grid, ProductCard } from "./product-card";
import { useShop } from "./provider";
import { Robot } from "@/components/shop/robot";

export function WishlistView() {
  const { wish, me } = useShop(), [cards, setCards] = useState<Card[] | null>(null), key = [...wish].join(",");
  useEffect(() => { if (me === undefined) return; let on = true; (key ? api<Card[]>("GET", `/products/by-ids?ids=${key}`) : Promise.resolve([])).then((c) => { if (on) setCards(c); }).catch(() => { if (on) setCards([]); }); return () => { on = false; }; }, [key, me]);
  const live = cards?.filter((c) => wish.has(c.id));
  if (!live) return <Grid>{[1, 2, 3, 4].map((x) => <CardSkeleton key={x} />)}</Grid>;
  return <>{!me && live.length > 0 && <Notice className="mb-6"><Link href="/login?next=/wishlist" className="link">Sign in</Link> to keep this list on all your devices.</Notice>}{live.length ? <Grid>{live.map((p) => <ProductCard key={p.id} p={p} />)}</Grid> : <Empty title="Nothing saved yet" art={<Robot pose="shelf" stand="kit-arduino" />} action={<Button asChild><Link href="/products">Browse parts</Link></Button>}>Tap the heart on any product to keep it here.</Empty>}</>;
}
