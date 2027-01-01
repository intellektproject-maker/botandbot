"""Upload slots: every slot has a prompt, a picture lands where its name says, and roles are respected."""
import io

from PIL import Image

from app.services import store_settings


def _photo():
    buf = io.BytesIO()
    Image.new("RGB", (2400, 1000), "#123456").save(buf, "JPEG")
    return buf.getvalue()


def _upload(s):
    return s.api("POST", "/admin/uploads/image", files={"file": ("hero-1.jpg", _photo(), "image/jpeg")})["url"]


def test_every_slot_has_a_prompt_size_and_unique_file_name(staff):
    slots = [x for g in staff().api("GET", "/admin/pictures")["groups"] for x in g["slots"]]
    assert {"hero-1", "hero-1-mobile", "promo-2", "cat-sensors", "project-robotic-arm", "section-bulk", "guide-boards", "logo"} <= {x["key"] for x in slots}
    assert len({x["key"] for x in slots}) == len(slots)
    assert all(x["prompt"] and x["width"] and x["height"] and x["can_edit"] for x in slots)


def test_a_new_banner_picture_shows_on_the_home_page_and_replaces_its_film(staff, shopper):
    s = staff()
    url = _upload(s)
    assert s.api("PUT", "/admin/pictures/hero-1", json={"url": url})["own"] is True
    hero = [b for b in shopper.api("GET", "/home")["banners"] if b["placement"] == "hero"][0]
    assert hero["image_url"] == url
    assert s.api("PUT", "/admin/pictures/hero-1", json={"url": ""})["url"] == "/studio/scenes/hero-1.webp"


def test_product_photos_land_by_sku_and_number(staff, product):
    s, v = staff(), product()
    one, two, new = _upload(s), _upload(s), _upload(s)
    for name, url in ((f"{v.sku}-1", one), (f"{v.sku.lower()}-2", two), (f"{v.sku}-1", new)):
        assert s.api("POST", "/admin/pictures/products", json={"name": name, "url": url})["product_id"] == v.product_id
    assert [i["url"] for i in s.api("GET", f"/admin/products/{v.product_id}")["images"]] == [new, two]
    s.api("POST", "/admin/pictures/products", 404, json={"name": "NOPE-1", "url": one})


def test_pictures_respect_roles_and_refuse_odd_addresses(staff, shopper):
    staff("Support").api("PUT", "/admin/pictures/hero-1", 403, json={"url": ""})
    assert shopper.api("GET", "/admin/pictures", None).get("error")
    staff().api("PUT", "/admin/pictures/hero-1", 422, json={"url": "javascript:alert(1)"})


def test_artwork_reaches_the_store_and_can_be_taken_away(staff, shopper):
    s = staff()
    url = _upload(s)
    for key in ("robot-cart", "wide-sensors", "page-kits"):
        assert s.api("PUT", f"/admin/pictures/{key}", json={"url": url})["own"] is True
    shown = shopper.api("GET", "/store")["artwork"]["pictures"]
    assert {shown[k] for k in ("robot-cart", "wide-sensors", "page-kits")} == {url} and shown["robot-hello"].startswith("/studio/")
    for key in ("robot-cart", "wide-sensors", "page-kits"):
        s.api("PUT", f"/admin/pictures/{key}", json={"url": ""})
    assert shopper.api("GET", "/store")["artwork"]["pictures"] == store_settings.ARTWORK  # back to the pictures that ship with the store


def test_every_picture_that_ships_with_the_store_is_there():
    from pathlib import Path
    public = Path(__file__).parents[2] / "frontend/public"
    missing = [u for u in store_settings.ARTWORK.values() if not (public / u.lstrip("/")).is_file()]
    assert not missing


def test_films_go_to_film_places_only(staff, shopper):
    s = staff()
    s.api("POST", "/admin/uploads/film", 415, files={"file": ("hero-1-film.mp4", b"not a film at all", "video/mp4")})
    film = s.api("POST", "/admin/uploads/film", files={"file": ("hero-1-film.mp4", b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64, "video/mp4")})["url"]
    assert film.endswith(".mp4")
    s.api("PUT", "/admin/pictures/hero-1", 422, json={"url": film})
    s.api("PUT", "/admin/pictures/hero-1-film", 422, json={"url": _upload(s)})
    s.api("PUT", "/admin/pictures/hero-1-film", json={"url": film})
    assert next(b for b in shopper.api("GET", "/home")["banners"] if b["placement"] == "hero")["video_url"] == film
    s.api("PUT", "/admin/pictures/hero-1-film", json={"url": ""})


def test_uploads_are_copied_once_and_can_be_put_back(monkeypatch, tmp_path):
    """Against a small stand-in for a bucket."""
    from types import SimpleNamespace

    from app import uploads_backup as u
    stored: dict[str, bytes] = {}

    class Bucket:
        def __init__(self):
            self.objects = SimpleNamespace(filter=lambda Prefix: [SimpleNamespace(key=k, size=len(v), Object=lambda v=v: SimpleNamespace(download_file=lambda p: open(p, "wb").write(v))) for k, v in list(stored.items()) if k.startswith(Prefix)])

        def upload_file(self, path, key):
            stored[key] = open(path, "rb").read()

        def put_object(self, Key, Body):
            stored[Key] = Body
    monkeypatch.setattr(u, "ROOT", tmp_path)
    monkeypatch.setattr(u, "_bucket", Bucket)
    monkeypatch.setattr(u.config, "uploads_backup_bucket", "copies")
    photo = tmp_path / "public/products/a.webp"
    photo.parent.mkdir(parents=True)
    photo.write_bytes(b"photo")
    assert u.save() == 1 and u.save() == 0 and stored[u.STAMP].startswith(b"1 files")
    photo.unlink()
    stored["uploads/../../outside"] = b"bad"
    assert u.restore() == 1 and photo.read_bytes() == b"photo" and not (tmp_path.parent.parent / "outside").exists()


def test_a_night_without_a_backup_is_reported_once(monkeypatch, staff, db):
    from datetime import timedelta
    from io import BytesIO
    from types import SimpleNamespace

    from sqlalchemy import delete, func, select

    from app import uploads_backup as u
    from app.models import Notification, SecurityEvent, utcnow
    from app.workers.jobs import JOBS, backup_watch
    times = []
    proof = []
    monkeypatch.setattr(u, "_bucket", lambda: SimpleNamespace(objects=SimpleNamespace(filter=lambda Prefix: [SimpleNamespace(last_modified=t) for t in times] if Prefix == "db-" else proof)))
    assert backup_watch() == 0  # no bucket
    monkeypatch.setattr(u.config, "uploads_backup_bucket", "copies")
    assert backup_watch() == 0  # a bucket for pictures only
    times[:] = [utcnow() - timedelta(hours=54), utcnow() - timedelta(hours=6)]
    assert backup_watch() == 0
    state = lambda: next(c for c in staff().api("GET", "/admin/security")["controls"] if c["name"] == "Nightly backup")  # noqa: E731
    assert state()["ok"]
    tested = lambda hours: proof.__setitem__(slice(None), [SimpleNamespace(last_modified=utcnow() - timedelta(hours=hours), get=lambda: {"Body": BytesIO(b"Backup 20270101-2030 works: 5 products\n")})])  # noqa: E731
    tested(6)
    assert backup_watch() == backup_watch() == 0 and "Backup 20270101-2030 works: 5 products." in state()["detail"]
    assert db.scalar(select(func.count()).select_from(SecurityEvent).where(SecurityEvent.kind == "backup_tested")) == 1
    tested(54)  # the backup arrived, but nobody could put it back
    assert backup_watch() == 1 and not state()["ok"] and "could not be tested" in state()["detail"]
    db.execute(delete(SecurityEvent).where(SecurityEvent.kind == "backup_missing"))
    db.execute(delete(Notification).where(Notification.dedupe_key.like("email:staff:backup:%")))
    db.commit()
    times.pop()
    assert backup_watch() == 1 and backup_watch() == 0 and "backup_watch" in JOBS
    assert not state()["ok"] and db.scalar(select(SecurityEvent.level).where(SecurityEvent.kind == "backup_missing")) == "high"
    assert "did not run" in db.scalar(select(Notification.subject).where(Notification.dedupe_key.like("email:staff:backup:%")))
