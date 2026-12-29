# Design

Professional, for adults, led by real photographs. White space and thin lines do the work. Colour marks what you can press.

## Base

| Part | Value | Where it is set |
| --- | --- | --- |
| Brand blue | `#1452f0`, buttons and progress | `--brand` in `frontend/app/globals.css` |
| Navy | `#0b1424`, header, footer, dark bands | `--navy` |
| Accent | `#0fa3c4`, small highlights only | `--accent` |
| Headings | Archivo 650 | `--font-display` |
| Text | Inter 15 px, 14 px on laptops, 16 px in form fields on phones | `--font-sans` |
| Codes and SKUs | JetBrains Mono | `--font-mono` |
| Corners | 4, 6, 8 and 10 px | `--radius-*` |
| Widths tested | 360, 768, 1024, 1440 px | `frontend/e2e/layout.spec.ts` |

Light and dark use the same names, so a new part needs no extra work for dark mode. Use the names, never a raw colour.

## Size of text and spacing

Many Windows laptops show pages at 125% or 150%, so a wide screen has only about 1395 by 704 page pixels. The site is made a little smaller from 1024 pixels wide so that the banner and the first offers fit there. Sizes are in `rem` and follow the root size in `globals.css`. Use `rem` or `var(--body)` for text, not fixed pixels.

## Motion

Movement shows what happened: a price rolls to its new number, the cart drawer slides in, a picture grows a little under the pointer. The robot on the home page is a real 3D model, rendered to 36 pictures that turn as you drag. It weighs less than a 3D library and works on old phones. Everything stops for people who ask their device for less motion.

"From our shelf to your door" on the home page is a line drawing of an order: picked, checked, packed, delivered. It is our own drawing, in `components/home/order-line.tsx`, with no animation library. One 12 second clock moves every part, only while the drawing is on the screen. Change the words of each step in `STEPS` at the top of that file.

The genie comes once in a visit, after 70 seconds with the store on the screen. He is one picture (`public/studio/genie/genie.webp`) on a grid of points that the graphics card moves: `components/shop/genie-gl.ts` holds the movement, `genie-stage.tsx` the order of events and his words, `genie.tsx` when he may come. Nothing of him is loaded in the first minute. He never comes during checkout or sign-in, while someone types, or over an open panel. The movement is made for this picture, so a new character needs new positions for the arm, head and eyes in the shader. Time, words and on or off are in the admin under Settings, Assistant.

## Tools: used and not used

The brief named 15 tools and asked not to install all of them. These were chosen for speed and for one consistent look.

| Tool | Used? | Reason |
| --- | --- | --- |
| shadcn/ui | Yes, its way of building parts on Radix | Accessible menus, dialogs and tabs, with our own look |
| Tailwind CSS | Yes | All styles |
| Motion | Yes | Page and drawer movement |
| Lucide | Yes | All icons |
| Playwright | Yes | Layout, accessibility and purchase checks |
| Context7, 21st.dev, shadcn and Playwright connectors | Listed in `.mcp.json` for the next developer | They could not be reached from the place this was built |
| Magic UI, Aceternity UI, Origin UI | Ideas only, written again in our own code | Their parts bring their own style, and some are heavy |
| React Bits, HyperUI, 21st.dev | No code used | Same reason |
| GSAP | No | Motion already does it. Two animation libraries would slow phones |
| Three.js, React Three Fiber | No | About 600 KB for one robot. The 36 pictures do the same job |
| Fontshare | No | Archivo and Inter have open licences that clearly allow self-hosting |

## Licences

| Asset | Source | Licence |
| --- | --- | --- |
| Photographs in `public/studio/scenes`, the genie in `public/studio/genie` | Supplied by the owner | The owner's |
| Small product stand-ins in `public/studio` | Modelled and rendered for this store | The owner's |
| Archivo, Inter, JetBrains Mono | Font files in `app/fonts`, with their licence texts | SIL Open Font License 1.1 |
| Lucide icons | npm | ISC |
| Radix, Motion, Recharts, Tiptap, Sonner, NumberFlow, Tailwind, Next.js, React | npm | MIT |

robu.in and Tomson Electronics were references for how a parts shop is organised. No text, picture, logo or layout was copied.

## Add a page

1. Start from `components/ui` and the `.wrap` and `.panel` classes.
2. Put one main action on the page, in brand blue. Everything else is an outline button or a link.
3. Add its address to the list in `e2e/layout.spec.ts`. The checks then cover it at four widths.
4. For a new picture, add a slot in `backend/app/services/picture_slots.py`. The owner can then replace it in the admin.
