"use client";
import { X } from "lucide-react";
import { Dialog } from "radix-ui";
import { cn } from "@/lib/format";

type Props = { open: boolean; onOpenChange: (v: boolean) => void; title: string; description?: string; hideTitle?: boolean; children: React.ReactNode; className?: string; side?: "center" | "right" | "bottom" };

/** One accessible overlay for dialogs, side sheets and bottom sheets. */
export function Overlay({ open, onOpenChange, title, description, hideTitle, children, className, side = "center" }: Props) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-navy/45 backdrop-blur-[2px] data-[state=open]:animate-fade" />
        <Dialog.Content className={cn(
          "fixed z-50 flex max-h-dvh flex-col bg-bg shadow-2xl outline-none",
          side === "center" && "inset-x-0 bottom-0 max-h-[92dvh] rounded-t-xl data-[state=open]:animate-up sm:inset-auto sm:left-1/2 sm:top-1/2 sm:w-[min(92vw,34rem)] sm:-translate-x-1/2 sm:-translate-y-1/2 sm:rounded-xl sm:data-[state=open]:animate-fade",
          side === "right" && "inset-y-0 right-0 w-[min(100vw,27rem)] data-[state=open]:animate-side",
          side === "bottom" && "inset-x-0 bottom-0 max-h-[88dvh] rounded-t-xl data-[state=open]:animate-up", className)}>
          <div className={cn("flex items-start justify-between gap-4 px-5 pb-3 pt-5", hideTitle && "absolute right-0 top-0 z-10 p-3")}>
            <div className={cn(hideTitle && "sr-only")}>
              <Dialog.Title className="text-lg font-bold">{title}</Dialog.Title>
              {description ? <Dialog.Description className="mt-1 text-sm text-muted">{description}</Dialog.Description> : <Dialog.Description className="sr-only">{title}</Dialog.Description>}
            </div>
            <Dialog.Close className="grid size-10 shrink-0 place-items-center rounded-full bg-bg/80 hover:bg-tile" aria-label="Close"><X className="size-5" /></Dialog.Close>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto px-5 pb-5">{children}</div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
