"use client";
import Image from "@tiptap/extension-image";
import { EditorContent, useEditor, useEditorState } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import { Bold, Code, Heading2, Heading3, ImagePlus, Italic, Link2, List, ListOrdered, Quote, Redo2, Undo2 } from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { message } from "@/lib/api";
import { cn } from "@/lib/format";
import { uploadImage } from "./ui";

const Tool = ({ name, icon: Icon, act, active = false }: { name: string; icon: typeof Bold; act: () => void; active?: boolean }) => <button type="button" title={name} aria-label={name} aria-pressed={active} onClick={act} className={cn("grid size-9 place-items-center rounded-sm hover:bg-tile", active && "bg-tile text-link")}><Icon className="size-4.5" /></button>;

/** Formatting only: the API cleans the result with an allow-list before it is stored. */
export function RichText({ label, value, onChange }: { label: string; value: string; onChange: (html: string) => void }) {
  const file = useRef<HTMLInputElement>(null), [url, setUrl] = useState<string | null>(null);
  const editor = useEditor({
    extensions: [StarterKit.configure({ heading: { levels: [2, 3] }, link: { openOnClick: false, protocols: ["https", "http", "mailto"] } }), Image], content: value, immediatelyRender: false,
    editorProps: { attributes: { class: "prose-shop min-h-44 max-w-none px-4 py-3 outline-none", role: "textbox", "aria-multiline": "true", "aria-label": label } },
    onUpdate: ({ editor: e }) => onChange(e.isEmpty ? "" : e.getHTML()),
  });
  const on = useEditorState({ editor, selector: ({ editor: e }) => ({ b: !!e?.isActive("bold"), i: !!e?.isActive("italic"), h2: !!e?.isActive("heading", { level: 2 }), h3: !!e?.isActive("heading", { level: 3 }), ul: !!e?.isActive("bulletList"), ol: !!e?.isActive("orderedList"), q: !!e?.isActive("blockquote"), c: !!e?.isActive("codeBlock"), a: !!e?.isActive("link") }) });
  if (!editor) return <div className="h-60 rounded-md border bg-surface" />;
  const run = () => editor.chain().focus();
  const tool = (name: string, icon: typeof Bold, act: () => void, active = false) => <Tool name={name} icon={icon} act={act} active={active} />;
  return (
    <div><span className="mb-1.5 block text-sm font-semibold">{label}</span>
      <div className="rounded-md border focus-within:border-link">
        <div role="toolbar" aria-label={`Formatting for ${label}`} className="flex flex-wrap gap-0.5 border-b bg-surface p-1">
          {tool("Bold", Bold, () => run().toggleBold().run(), on?.b)}{tool("Italic", Italic, () => run().toggleItalic().run(), on?.i)}{tool("Heading", Heading2, () => run().toggleHeading({ level: 2 }).run(), on?.h2)}{tool("Small heading", Heading3, () => run().toggleHeading({ level: 3 }).run(), on?.h3)}
          {tool("Bullets", List, () => run().toggleBulletList().run(), on?.ul)}{tool("Numbers", ListOrdered, () => run().toggleOrderedList().run(), on?.ol)}{tool("Quote", Quote, () => run().toggleBlockquote().run(), on?.q)}{tool("Code", Code, () => run().toggleCodeBlock().run(), on?.c)}
          {tool("Link", Link2, () => setUrl(editor.getAttributes("link").href ?? "https://"), on?.a)}<Tool name="Picture" icon={ImagePlus} act={() => file.current?.click()} /><span className="ml-auto flex">{tool("Undo", Undo2, () => run().undo().run())}{tool("Redo", Redo2, () => run().redo().run())}</span>
        </div>
        {url !== null && <div className="flex gap-2 border-b p-2"><input autoFocus aria-label="Link address" value={url} onChange={(e) => setUrl(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); e.currentTarget.nextElementSibling?.dispatchEvent(new MouseEvent("click", { bubbles: true })); } }} className="h-9 flex-1 rounded-sm border bg-bg px-2.5" /><button type="button" className="rounded-sm bg-brand px-3 text-sm font-semibold text-white" onClick={() => { const ok = /^(https?:\/\/|mailto:|\/)\S+/.test(url); if (ok) run().extendMarkRange("link").setLink({ href: url }).run(); else run().extendMarkRange("link").unsetLink().run(); setUrl(null); }}>Set link</button></div>}
        <EditorContent editor={editor} />
      </div>
      <input ref={file} type="file" accept="image/jpeg,image/png,image/webp" className="sr-only" tabIndex={-1} aria-hidden onChange={async (e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) try { run().setImage({ src: await uploadImage(f), alt: "" }).run(); } catch (x) { toast.error(message(x)); } }} />
    </div>
  );
}
