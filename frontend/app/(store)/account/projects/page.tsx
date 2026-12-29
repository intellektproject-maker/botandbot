import type { Metadata } from "next";
import { SavedProjects } from "@/components/account/overview";

export const metadata: Metadata = { title: "Saved projects", robots: { index: false } };
export default function Page() { return <SavedProjects />; }
