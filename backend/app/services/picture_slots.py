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
        return {"key": self.key, "name": self.name, "file": f"{self.key}.{'png' if self.key.startswith(('logo', 'favicon')) else 'jpg'}", "width": self.size[0], "height": self.size[1], "prompt": self.prompt, "url": self.url,
                "own": bool(self.url) and not self.url.startswith("/studio/"), "can_edit": self.perm in perms}


STUDIO = {*(f"hero-{n}{x}" for n in (1, 2, 3) for x in ("", "-mobile")), "promo-1", "promo-2", *(f"cat-{s}" for s in CATEGORY_SUBJECT), *(f"project-{s}" for s in PROJECT_SUBJECT), *(k for k, _ in GUIDES.values()), "section-bulk", "section-builder", "section-about"}


def studio(key: str) -> str:
    """The stand-in picture that ships with the store, for when an uploaded one is removed."""
    return f"/studio/scenes/{key}.webp" if key in STUDIO else ""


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
                       Slot(f"hero-{n}-mobile", f"{b.title}, on phones", (1080, 1350), text.format(place=TALL), "marketing.manage", b.mobile_image_url or "", setter(b, "mobile_image_url"))]
        else:
            promos.append(Slot(f"promo-{n}", b.title, (1200, 900), PROMO[(n - 1) % len(PROMO)], "marketing.manage", b.image_url or "", setter(b, "image_url")))
    cats = [Slot(f"cat-{c.slug}", c.name, (1200, 900), CATEGORY + CATEGORY_SUBJECT.get(c.slug, f"a tidy group of typical items from the “{c.name}” section of an electronics store") + ".", "products.manage", c.image_url or "", setter(c, "image_url"))
            for c in db.scalars(select(Category).where(Category.parent_id.is_(None), Category.is_active).order_by(Category.position, Category.id))]
    projects = [Slot(f"project-{p.slug}", p.title, (1600, 1200), PROJECT.format(size="1600 x 1200") + PROJECT_SUBJECT.get(p.slug, f"{p.title}. {p.summary}").rstrip(".") + ".", "content.manage", p.image_url or "", setter(p, "image_url"))
                for p in db.scalars(select(ProjectTemplate).order_by(ProjectTemplate.id))]
    posts = []
    for post in db.scalars(select(BlogPost).order_by(BlogPost.id.desc()).limit(60)):
        key, subject = GUIDES.get(post.slug, (f"post-{post.slug}", post.title))
        posts.append(Slot(key, post.title, (1600, 900), PROJECT.format(size="1600 x 900") + subject + ".", "content.manage", post.cover_url or "", setter(post, "cover_url")))
    saved = store_settings.all_settings(db)
    sections = [Slot(k, name, size, prompt, "settings.manage", saved[g].get(f, ""), setting(g, f)) for k, (g, f, name, size, prompt) in SECTIONS.items()]
    brands = [Slot(f"brand-{b.slug}", b.name, (400, 200), "Use the official logo that your supplier or the brand gives to its sellers. Do not generate one.", "products.manage", b.logo_url or "", setter(b, "logo_url")) for b in db.scalars(select(Brand).where(Brand.is_active).order_by(Brand.name))]
    return [("Home banners", "Leave the left half quiet, because the heading goes there.", heroes), ("Promotion tiles", "Two tiles under the best sellers.", promos), ("Categories", "Use one background and one camera angle for all of them.", cats),
            ("Projects", "Shown on project cards and at the top of each project page.", projects), ("Sections, logo and icon", "Wide panels on the home page, and your brand.", [s for s in sections if not s.key.startswith(("logo", "favicon"))] + [s for s in sections if s.key.startswith(("logo", "favicon"))]),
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
