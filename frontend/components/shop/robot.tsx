"use client";
import Image from "next/image";
import { ProductArt } from "@/components/art";
import { useShop } from "./provider";

type Pose = "avatar" | "hello" | "cart" | "parcel" | "search" | "shelf" | "unplugged" | "repair";

/** The store robot in one of its poses. Until its picture is uploaded in the admin, a product picture stands in, or nothing. */
export function Robot({ pose, stand, sizes = "240px" }: { pose: Pose; stand?: string; sizes?: string }) {
  const { store } = useShop(), url = store.artwork.pictures[`robot-${pose}`];
  if (!url) return stand ? <span className="mx-auto block size-36"><ProductArt name={stand} /></span> : null;
  return <span className="relative mx-auto block size-52"><Image src={url} alt="" fill sizes={sizes} className="object-contain" /></span>;
}
