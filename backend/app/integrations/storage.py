"""Uploads. Images are decoded and re-encoded, so nothing the uploader hid in the file survives. Private files are never public."""
import io
import secrets
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from ..config import config
from ..errors import ApiError
from ..security.vault import seal_bytes, unseal_bytes

Image.MAX_IMAGE_PIXELS = 40_000_000
ROOT = Path(config.media_dir)


def _s3():
    import boto3
    return boto3.client("s3", endpoint_url=config.s3_endpoint_url, aws_access_key_id=config.s3_access_key_id,
                        aws_secret_access_key=config.s3_secret_access_key, region_name=config.s3_region)


def _put(key: str, data: bytes, content_type: str, private: bool = False) -> str:
    if private:
        data, content_type = seal_bytes(data), "application/octet-stream"
    if config.storage_backend == "s3":
        bucket = (config.s3_private_bucket if private else config.s3_bucket) or ""
        if not bucket or (not private and not config.s3_public_url):
            raise ApiError(503, "storage_not_configured", "File storage is not fully configured on the server.")
        _s3().put_object(Bucket=bucket, Key=key, Body=data, ContentType=content_type, CacheControl="private" if private else "public, max-age=31536000, immutable")
        return f"private:{key}" if private else f"{config.s3_public_url.rstrip('/')}/{key}"
    path = ROOT / ("private" if private else "public") / key
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return f"private:{key}" if private else f"/media/{key}"


def save_image(data: bytes, folder: str, max_side: int = 1600) -> str:
    if len(data) > 8 * 1024 * 1024:
        raise ApiError(413, "too_large", "Images can be up to 8 MB.")
    try:
        img = Image.open(io.BytesIO(data))
        if img.format not in ("JPEG", "PNG", "WEBP", "AVIF"):
            raise ApiError(415, "bad_image", "Upload a JPG, PNG, WebP or AVIF image.")
        img.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError) as e:
        raise ApiError(415, "bad_image", "That file is not a readable image.") from e
    img = ImageOps.exif_transpose(img)
    img = img.convert("RGBA" if img.mode in ("RGBA", "LA", "P") else "RGB")
    img.thumbnail((max_side, max_side))
    out = io.BytesIO()
    img.save(out, "WEBP", quality=84, method=5)
    return _put(f"{folder}/{secrets.token_hex(12)}.webp", out.getvalue(), "image/webp")


def save_pdf(data: bytes, folder: str, private: bool = False) -> str:
    if len(data) > 12 * 1024 * 1024:
        raise ApiError(413, "too_large", "PDFs can be up to 12 MB.")
    if not data.startswith(b"%PDF-"):
        raise ApiError(415, "bad_pdf", "Upload a PDF file.")
    refuse_active_pdf(data)
    return _put(f"{folder}/{secrets.token_hex(12)}.pdf", data, "application/pdf", private)


ACTIVE = {"/JavaScript", "/JS", "/Launch", "/EmbeddedFiles", "/EmbeddedFile", "/RichMedia", "/SubmitForm", "/ImportData", "/XFA"}


def refuse_active_pdf(data: bytes) -> None:
    """A PDF can carry scripts, attachments and programs to start. A purchase order or a datasheet needs none of them."""
    from pypdf import PdfReader
    from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ApiError(415, "bad_pdf", "Remove the password from that PDF, then upload it again.")
        if len(reader.pages) > 2000:
            raise ApiError(415, "bad_pdf", "That PDF has too many pages.")
        todo, seen = [reader.trailer.get("/Root")], set()
        todo += [reader.pages[n] for n in range(len(reader.pages))]
        while todo and len(seen) < 200_000:
            item = todo.pop()
            if isinstance(item, IndirectObject):
                if (item.idnum, item.generation) in seen:
                    continue
                seen.add((item.idnum, item.generation))
                item = item.get_object()
            if isinstance(item, DictionaryObject):
                for k, v in item.items():
                    if k in ACTIVE or (k == "/S" and v in ACTIVE):
                        raise ApiError(415, "bad_pdf", "That PDF contains scripts or attachments, so we cannot accept it. Print it to a new PDF and upload that.")
                    if k != "/Parent":
                        todo.append(v)
            elif isinstance(item, ArrayObject):
                todo.extend(item)
    except ApiError:
        raise
    except Exception as e:  # a broken file can fail in many ways, and all of them mean the same to the person
        raise ApiError(415, "bad_pdf", "That PDF could not be read.") from e


def save_film(data: bytes, folder: str) -> str:
    """A short silent loop for the home banner. Only MP4, because every browser plays it."""
    if len(data) > 12 * 1024 * 1024:
        raise ApiError(413, "too_large", "Films can be up to 12 MB. Aim for less than 4 MB so that the page stays fast.")
    if data[4:8] != b"ftyp":
        raise ApiError(415, "bad_film", "Upload an MP4 film.")
    return _put(f"{folder}/{secrets.token_hex(12)}.mp4", data, "video/mp4")


def read_private(ref: str) -> bytes:
    key = ref.removeprefix("private:")
    if config.storage_backend == "s3":
        return unseal_bytes(_s3().get_object(Bucket=config.s3_private_bucket, Key=key)["Body"].read())
    path = (ROOT / "private" / key).resolve()
    if not path.is_relative_to((ROOT / "private").resolve()) or not path.is_file():
        raise ApiError(404, "not_found", "That file could not be found.")
    return unseal_bytes(path.read_bytes())


def delete_private(ref: str) -> None:
    key = ref.removeprefix("private:")
    if config.storage_backend == "s3":
        _s3().delete_object(Bucket=config.s3_private_bucket, Key=key)
        return
    path = (ROOT / "private" / key).resolve()
    if path.is_relative_to((ROOT / "private").resolve()):
        path.unlink(missing_ok=True)
        from ..uploads_backup import forget
        forget(key)


def is_ours(url: str) -> bool:
    return url.startswith("/media/") or bool(config.s3_public_url and url.startswith(config.s3_public_url.rstrip("/") + "/"))


def pdf_text(data: bytes, limit: int = 200_000) -> str:
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError
    try:
        reader = PdfReader(io.BytesIO(data))
        return "\n\n".join((p.extract_text() or "") for p in reader.pages[:200])[:limit].replace("\x00", "")
    except (PyPdfError, ValueError, KeyError) as e:
        raise ApiError(415, "bad_pdf", "That PDF could not be read.") from e
