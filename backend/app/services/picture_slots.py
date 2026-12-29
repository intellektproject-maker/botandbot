"""Every picture the store design uses, with the size, the file name and a ready prompt for each one.

The admin shows these as upload slots. A file named like the slot (cat-sensors.jpg) can be dropped in bulk and lands in the right place.
Product photos follow the pattern SKU-1.jpg, SKU-2.jpg and are attached to the product with that SKU."""
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..errors import ApiError, not_found
from ..models import Banner, BlogPost, Brand, Category, ProductImage, ProductVariant, ProjectTemplate
from . import store_settings

LOOK = ("Same series as before: premium industrial product photography, neutral colour grading, soft studio light from the upper left, natural shadows, realistic materials, no cartoon style, no people, no text, no logos.")
CLEAN_UP = ("Replace only the background with pure white, colour #FFFFFF. Keep the product exactly as it is: same shape, colour, pins, connectors, printed text and proportions. Do not add, remove or redraw any part. "
            "Add one soft natural shadow under the product. Centre it in a square frame with an 8 percent margin, 1600 x 1600.")
HERO = [
    "Wide cinematic product photograph of a modern six-axis collaborative robot arm in brushed aluminium and matte white, with thin electric blue accent rings at the joints. It holds a green circuit board in a precise two-finger gripper. Dark navy studio background, colour #0A1426, with a soft blue rim light from behind and gentle fog. {place} Shot on a 70 mm lens, shallow depth of field, sharp focus on the gripper, photorealistic, no text, no logos, no people.",
    "Macro product photograph of development boards and sensor modules arranged with precise spacing on a light grey stone surface: a blue microcontroller board, a black Wi-Fi module board, an ultrasonic distance sensor, a small OLED display and jumper wires. Background softly lit light grey, colour #E9EDF2. {place} Soft daylight from the upper left, crisp shadows, photorealistic detail on solder joints and pins, no readable text, no logos, no people.",
    "Photograph of a professional robotics learning kit, open on a clean white workbench: a graphite carrying case with foam slots that hold motors, wheels, sensors, a controller board and tools, with an assembled four-wheel robot chassis beside it. Behind it, a soft, blurred, bright engineering lab. {place} Natural window light, realistic materials, calm and premium, photorealistic, no text, no logos, no people.",
]
WIDE = "The subject stands in the right 45 percent of the frame. The left half is empty background for a heading. Wide composition, 2400 x 1000."
TALL = "Vertical composition, 1080 x 1350. The subject fills the lower 60 percent. The top 40 percent is empty background for a heading."
PROMO = [
    "Studio photograph of a NEMA 17 stepper motor, a metal gear servo and a brushless motor grouped on a dark graphite surface, low three-quarter angle, electric blue rim light, soft reflections, subject on the right, empty dark space on the left, photorealistic, 1200 x 900, no text, no logos.",
    "Studio photograph of a lithium battery pack, two 18650 cells and a compact DC-DC converter module on a light grey surface, three-quarter angle, soft shadow, subject on the right, clean empty space on the left, photorealistic, 1200 x 900, no text, no logos.",
]
CATEGORY = "Catalogue product photograph, three-quarter view from slightly above, group centred with even margins, seamless light grey background colour #EEF1F5, soft studio light from the upper left, one soft contact shadow, sharp focus everywhere, photorealistic, 1200 x 900, no text, no logos, no people. Subject: "
CATEGORY_SUBJECT = {
    "development-boards": "a blue microcontroller board, a black Wi-Fi development board and a green single-board computer, standing and leaning on each other",
    "sensors": "an ultrasonic distance sensor with two metal cylinders, a small round LiDAR, a white dome motion sensor and a gas sensor module",
    "robotics": "a two-wheel robot chassis with rubber tyres, a servo motor, a stepper motor and a small metal gripper",
    "electronics": "a white breadboard with resistors, electrolytic capacitors, a few LEDs, a DIP chip and coloured jumper wires, neatly laid out",
    "communication-modules": "a LoRa module with a short antenna, a GPS module with a ceramic patch and a GSM module with a coiled antenna",
    "power-and-batteries": "a lithium battery pack, two 18650 cells in a holder, an enclosed metal power supply and a small buck converter",
    "tools-and-accessories": "a soldering station with its iron in the stand, a digital multimeter with probes and precision pliers",
    "educational-kits": "an open graphite kit case with foam slots that hold a controller board, sensors, motors and wheels",
}
PROJECT = "Editorial photograph of a finished electronics project on a clean engineering workbench, natural side light, shallow depth of field, realistic wiring and materials, calm neutral colours with one electric blue accent, {size}, no text, no logos, no faces. Project: "
PROJECT_SUBJECT = {
    "line-follower-robot": "a compact two-wheel robot that follows a black tape line on a white floor, seen from a low front angle",
    "obstacle-avoidance-robot": "a small wheeled robot with an ultrasonic sensor on a servo, stopped in front of a cardboard box",
    "bluetooth-controlled-robot": "a four-wheel robot on a floor beside a phone lying flat with a dark blank screen",
    "iot-home-automation": "a relay module and a Wi-Fi board in an open wall box beside a glowing lamp",
    "smart-irrigation": "a soil moisture probe in a potted plant, with a small pump, clear tubing and a controller in a weatherproof case",
    "rfid-attendance-system": "a hand holds a blank white card over a reader module next to a small lit display",
    "robotic-arm": "a four-joint desktop robot arm with metal brackets and servos that picks up a small blue cube",
    "mini-amr": "a round-cornered mobile robot base with a LiDAR on top, driving through a tidy corridor",
    "weather-monitoring-station": "a small outdoor weather station with a white louvred shield on a balcony at dawn",
    "esp32-camera": "a tiny camera board on a flexible desk stand, lens in sharp focus",
    "voice-controlled-robot": "a small tracked robot with a microphone module on top, on a wooden desk",
}
GUIDES = {
    "choose-your-first-development-board": ("guide-boards", "three development boards of different sizes in a row on a workbench"),
    "wire-hc-sr04-to-esp32-safely": ("guide-sensor", "an ultrasonic sensor on a breadboard with two resistors and a Wi-Fi board"),
    "lithium-battery-safety-for-robots": ("guide-battery", "lithium cells and a charger on a fireproof mat"),
}
SECTIONS = {
    "section-bulk": ("home", "bulk_image", "Bulk orders and institutions", (1600, 1200), "Photograph of a well organised electronics store room: shelves of tidy component bins without labels, sealed cartons and a packing table with circuit boards in antistatic bags. Cool neutral light, strong perspective lines, clean and professional, photorealistic, 1600 x 1200, no readable text, no logos, no people."),
    "section-builder": ("home", "builder_image", "Project Builder", (1600, 1200), "Top-down photograph of robot parts laid out in a precise grid on a dark navy surface: controller board, motor driver, two gear motors, two wheels, ultrasonic sensor, battery holder, jumper wires and screws. Even spacing, soft light, photorealistic, 1600 x 1200, no text, no logos."),
    "section-about": ("home", "about_image", "About us", (1600, 1000), "Photograph of a bright modern robotics lab in India in the morning: a workbench with a robot arm, an oscilloscope, soldering station and organised tools, large windows, plants, warm and neutral light, nobody in the frame, photorealistic, 1600 x 1000, no text, no logos."),
    "logo": ("branding", "logo_url", "Logo", (800, 200), 'Minimal professional logo for an industrial robotics and electronics store called "Botandbot". Clean geometric wordmark with a simple symbol built from two linked robot joints that form the letter b. Flat, one colour, deep ink on white, balanced at small sizes, no mascot, no face, no gradients.'),
    "logo-dark": ("branding", "logo_dark_url", "Logo for dark backgrounds", (800, 200), "The same logo in white on a transparent background."),
    "favicon": ("branding", "favicon_url", "Browser tab icon", (512, 512), "Only the symbol from the logo, centred on a solid deep blue square, readable at 16 pixels, no text."),
}

FILM = ("Animate this picture into a seamless 8 second loop. Locked camera. {move} The background light drifts very slowly. Start and end on the same frame. No new objects, no text, no cuts, no camera shake, silent. "
        "1920 x 800 or wider, 24 frames per second, MP4 with H.264, under 4 MB.")
MOVES = ["The robot arm lowers the circuit board by a few centimetres, turns its wrist slightly and returns.", "A soft band of daylight slides across the boards, and the small display lights up and dims.", "One wheel of the robot turns slowly, and dust moves in the window light."]

# --- pictures that live in the artwork setting ---------------------------------------------------------------------
HEADER = "Wide photograph, 2:1, main subject in the middle, calm edges that can be cropped, soft studio light from the upper left, neutral colours with one electric blue accent, realistic materials, photorealistic, {size}, no text, no logos, no people. Subject: "
HEADERS = {
    "products": ("All products", "tidy open trays of circuit boards, sensors, motors, wheels and cables on a white workbench, seen from a low angle"),
    "kits": ("Robot kits", "three assembled robots side by side on a light grey surface: a two-wheel robot, a four-wheel robot and a small desktop robot arm"),
    "offers": ("Offers", "a neat stack of plain cartons beside a motor, a battery pack and a controller board on a deep navy surface, with a thin electric blue light line behind them"),
    "new-arrivals": ("New arrivals", "a plain carton that has just been opened, with a new black circuit board on top of clean paper packing"),
    "best-sellers": ("Best sellers", "a blue microcontroller board, an ultrasonic sensor, a servo and a motor driver, placed in one straight row on a light grey stone surface"),
}
CATEGORY_WIDE = "the items stand in a loose row with space between them: "
ROBOT = ("Character: the Botandbot store robot, the same in every picture. A compact 40 centimetre service robot that looks like a real product from an industrial design studio, not a toy and not a cartoon. Rounded rectangular head with a dark glass visor and two short soft blue light bars as eyes, "
         "matte white shell, graphite joints, one thin electric blue ring at the neck, two slim arms with two-finger grippers, a low base with two rubber wheels. Realistic 3D product render, soft studio light from the upper left, one soft contact shadow, whole robot in the frame with a 10 percent margin, transparent background, {size} PNG, no text, no logos. Pose: ")
ROBOT_POSES = {
    "robot-avatar": ("Assistant picture in the chat", (512, 512), "head and shoulders only, facing the camera, head tilted by a few degrees, plain light grey background instead of transparent"),
    "robot-hello": ("Assistant page", (1200, 1200), "three-quarter view, one gripper raised in a small greeting"),
    "robot-cart": ("Empty cart", (1200, 1200), "holds an empty grey parts tray with both grippers and looks into it"),
    "robot-parcel": ("No orders yet, and order confirmed", (1200, 1200), "carries a plain closed cardboard box in front of its chest"),
    "robot-search": ("Nothing found", (1200, 1200), "looks at a small circuit board through a round magnifying glass"),
    "robot-shelf": ("Empty wishlist and saved projects", (1200, 1200), "places a small motor into an almost empty wall shelf"),
    "robot-unplugged": ("Page not found", (1200, 1200), "holds the two ends of an unplugged cable, one in each gripper"),
    "robot-repair": ("Something went wrong", (1200, 1200), "works on an open panel on its own arm with a small screwdriver"),
}
BUYERS = {
    "buyer-school": ("Schools", "a tidy school electronics lab with six identical kits set out on long tables, chairs pushed in, morning light"),
    "buyer-college": ("Colleges and research labs", "a college robotics lab with a mobile robot on the floor, a robot arm on a bench and a measuring instrument beside it"),
    "buyer-company": ("Companies and makers of products", "a small production bench with a row of finished circuit boards, a parts rack without labels and a soldering station"),
}


def artwork_slots(roots: list[Category]) -> list[tuple[str, str, list[tuple[str, str, tuple[int, int], str]]]]:
    wide = HEADER.format(size="1600 x 800")
    return [
        ("Store robot", "One character for quiet moments: the assistant, an empty cart, a page that does not exist. Make the first one, then give it to the generator as the reference for all others.",
         [(k, name, size, ROBOT.format(size=f"{size[0]} x {size[1]}") + pose + ".") for k, (name, size, pose) in ROBOT_POSES.items()]),
        ("Category banners", "The wide picture at the top of each category page. Without one, the page crops the category picture.",
         [(f"wide-{c.slug}", f"{c.name}, page banner", (1600, 800), wide + CATEGORY_WIDE + CATEGORY_SUBJECT.get(c.slug, f"typical items from the “{c.name}” section of an electronics store") + ".") for c in roots]),
        ("Page headers", "Shown beside the title of these pages.",
         [*((f"page-{k}", name, (1600, 800), wide + subject + ".") for k, (name, subject) in HEADERS.items()),
          ("page-sign-in", "Sign in and create account", (1200, 1400), "Vertical photograph of a quiet electronics workbench in the evening: a finished small robot under a desk lamp, organised tools on a dark wall, a deep navy shadow in the lower third for a short text, photorealistic, 1200 x 1400, no text, no logos, no people.")]),
        ("Who you supply", "Three cards on the bulk orders page. The cards appear when all three pictures are there.",
         [(k, name, (1200, 900), PROJECT.format(size="1200 x 900").replace("a finished electronics project on a clean engineering workbench", "a real working space").replace("Project: ", "Place: ") + subject + ".") for k, (name, subject) in BUYERS.items()]),
        ("Sharing and email", "What people see before they open the store.",
         [("share", "Link preview in WhatsApp and social apps", (1200, 630), HERO[0].format(place="The arm stands in the right 45 percent. The left half is dark and empty.") + " 1200 x 630."),
          ("mail-header", "Top of every email", (1200, 300), "Very wide, low photograph of a row of small electronic parts on a light grey surface: a board, a sensor, a motor and a wheel, large even gaps, soft light, photorealistic, 1200 x 300, no text, no logos.")]),
    ]


@dataclass
class Slot:
    key: str
    name: str
    size: tuple[int, int]
    prompt: str
    perm: str
    url: str
    put: Callable[[str], None] = field(repr=False)

    def json(self, perms: set[str]) -> dict[str, Any]:
        return {"key": self.key, "name": self.name, "file": f"{self.key}.{'mp4' if self.key.endswith('-film') else 'png' if self.key.startswith(('logo', 'favicon', 'robot-')) else 'jpg'}", "kind": "film" if self.key.endswith("-film") else "picture", "width": self.size[0], "height": self.size[1], "prompt": self.prompt, "url": self.url,
                "own": bool(self.url) and not self.url.startswith("/studio/"), "can_edit": self.perm in perms}


STUDIO = {*(f"hero-{n}{x}" for n in (1, 2, 3) for x in ("", "-mobile")), "promo-1", "promo-2", *(f"cat-{s}" for s in CATEGORY_SUBJECT), *(f"project-{s}" for s in PROJECT_SUBJECT), *(k for k, _ in GUIDES.values()), "section-bulk", "section-builder", "section-about"}


def studio(key: str) -> str:
    """The stand-in picture that ships with the store, for when an uploaded one is removed."""
    return store_settings.ARTWORK.get(key) or (f"/studio/scenes/{key}.webp" if key in STUDIO else "")


def groups(db: Session) -> list[tuple[str, str, list[Slot]]]:
    def setter(row: Any, attr: str, *also_clear: str) -> Callable[[str], None]:
        def put(url: str) -> None:
            setattr(row, attr, url or None)
            for other in also_clear:
                setattr(row, other, None)
        return put

    def setting(group: str, name: str) -> Callable[[str], None]:
        return lambda url: store_settings.save(db, group, {name: url}) and None

    heroes: list[Slot] = []
    promos: list[Slot] = []
    count = {"hero": 0, "promo": 0}
    for b in db.scalars(select(Banner).where(Banner.placement.in_(["hero", "promo"])).order_by(Banner.position, Banner.id)):
        count[b.placement] += 1
        n = count[b.placement]
        if b.placement == "hero":
            text = HERO[(n - 1) % len(HERO)]
            # The film belongs to the picture it was made from, so a new picture replaces both.
            heroes += [Slot(f"hero-{n}", b.title, (2400, 1000), text.format(place=WIDE), "marketing.manage", b.image_url or "", setter(b, "image_url", "video_url")),
                       Slot(f"hero-{n}-mobile", f"{b.title}, on phones", (1080, 1350), text.format(place=TALL), "marketing.manage", b.mobile_image_url or "", setter(b, "mobile_image_url")),
                       Slot(f"hero-{n}-film", f"{b.title}, film", (1920, 800), FILM.format(move=MOVES[(n - 1) % len(MOVES)]), "marketing.manage", b.video_url or "", setter(b, "video_url"))]
        else:
            promos.append(Slot(f"promo-{n}", b.title, (1200, 900), PROMO[(n - 1) % len(PROMO)], "marketing.manage", b.image_url or "", setter(b, "image_url")))
    every = list(db.scalars(select(Category).where(Category.is_active).order_by(Category.position, Category.id)))
    roots = [c for c in every if c.parent_id is None]

    def cat(c: Category, size: tuple[int, int], prompt: str) -> Slot:
        return Slot(f"cat-{c.slug}", c.name, size, prompt, "products.manage", c.image_url or "", setter(c, "image_url"))
    cats = [cat(c, (1200, 900), CATEGORY + CATEGORY_SUBJECT.get(c.slug, f"a tidy group of typical items from the “{c.name}” section of an electronics store") + ".") for c in roots]
    subs = [cat(c, (800, 640), CATEGORY.replace("1200 x 900", "800 x 640").replace("group centred", "one or two items, centred") + f"one or two typical products from the “{c.name}” section of an electronics store.") for r in roots for c in every if c.parent_id == r.id]
    projects = [Slot(f"project-{p.slug}", p.title, (1600, 1200), PROJECT.format(size="1600 x 1200") + PROJECT_SUBJECT.get(p.slug, f"{p.title}. {p.summary}").rstrip(".") + ".", "content.manage", p.image_url or "", setter(p, "image_url"))
                for p in db.scalars(select(ProjectTemplate).order_by(ProjectTemplate.id))]
    posts = []
    for post in db.scalars(select(BlogPost).order_by(BlogPost.id.desc()).limit(60)):
        key, subject = GUIDES.get(post.slug, (f"post-{post.slug}", post.title))
        posts.append(Slot(key, post.title, (1600, 900), PROJECT.format(size="1600 x 900") + subject + ".", "content.manage", post.cover_url or "", setter(post, "cover_url")))
    saved = store_settings.all_settings(db)
    sections = [Slot(k, name, size, prompt, "settings.manage", saved[g].get(f, ""), setting(g, f)) for k, (g, f, name, size, prompt) in SECTIONS.items()]
    pictures: dict[str, str] = saved["artwork"]["pictures"]

    def art(key: str) -> Callable[[str], None]:
        def put(url: str) -> None:
            now = store_settings.get(db, "artwork")["pictures"]
            store_settings.save(db, "artwork", {"pictures": {**{k: v for k, v in now.items() if k != key}, **({key: url} if url else {})}})
        return put
    extra = [(title, note, [Slot(k, name, size, prompt, "settings.manage", pictures.get(k, ""), art(k)) for k, name, size, prompt in rows]) for title, note, rows in artwork_slots(roots)]
    brands = [Slot(f"brand-{b.slug}", b.name, (400, 200), "Use the official logo that your supplier or the brand gives to its sellers. Do not generate one.", "products.manage", b.logo_url or "", setter(b, "logo_url")) for b in db.scalars(select(Brand).where(Brand.is_active).order_by(Brand.name))]
    return [("Home banners", "Leave the left half quiet, because the heading goes there. A film is optional and plays over its picture on computers.", heroes), ("Promotion tiles", "Two tiles under the best sellers.", promos), ("Categories", "Use one background and one camera angle for all of them.", cats),
            ("Projects", "Shown on project cards and at the top of each project page.", projects), ("Sections, logo and icon", "Wide panels on the home page, and your brand.", [s for s in sections if not s.key.startswith(("logo", "favicon"))] + [s for s in sections if s.key.startswith(("logo", "favicon"))]), *extra,
            ("Sub-categories", "Small tiles at the top of a category page. The store uses its own drawings until you add pictures.", subs),
            ("Guides and blog posts", "The cover of each article.", posts), ("Brand logos", "Only logos you are allowed to use.", brands)]


def find(db: Session, key: str) -> Slot:
    for _, _, slots in groups(db):
        for s in slots:
            if s.key == key:
                return s
    raise not_found("That picture")


def _by_sku(db: Session, sku: str) -> ProductVariant | None:
    return db.scalar(select(ProductVariant).where(func.lower(ProductVariant.sku) == sku.lower()))


def attach_photo(db: Session, name: str, url: str) -> dict[str, Any]:
    """BB-SEN-001-2 becomes the second photo of the product that has SKU BB-SEN-001."""
    m = re.fullmatch(r"(.+?)[-_ ](\d{1,2})", name.strip())
    n, v = 1, _by_sku(db, name.strip())  # a SKU can itself end in a number, so the whole name is tried first
    if not v and m:
        n, v = int(m[2]), _by_sku(db, m[1])
    if not v:
        raise ApiError(404, "no_match", f"No product has the SKU in “{name}”. Name photos like BB-SEN-001-1.jpg.")
    photos = v.product.images
    if n < 1 or n > 20:
        raise ApiError(422, "bad_number", "Number photos from 1 to 20.")
    if n <= len(photos):
        photos[n - 1].url = url
    else:
        photos.append(ProductImage(url=url, alt=v.product.name, position=len(photos)))
    db.flush()
    return {"product_id": v.product_id, "name": v.product.name, "position": min(n, len(photos))}
