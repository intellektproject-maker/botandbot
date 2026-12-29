"""Uploads. Images are decoded and re-encoded, so nothing the uploader hid in the file survives. Private files are never public."""
import io
import secrets
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from ..config import config
from ..errors import ApiError

Image.MAX_IMAGE_PIXELS = 40_000_000
ROOT = Path(config.media_dir)


def _s3():
    import boto3
    return boto3.client("s3", endpoint_url=config.s3_endpoint_url, aws_access_key_id=config.s3_access_key_id,
                        aws_secret_access_key=config.s3_secret_access_key, region_name=config.s3_region)


def _put(key: str, data: bytes, content_type: str, private: bool = False) -> str:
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
    return _put(f"{folder}/{secrets.token_hex(12)}.pdf", data, "application/pdf", private)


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
        return _s3().get_object(Bucket=config.s3_private_bucket, Key=key)["Body"].read()
    path = (ROOT / "private" / key).resolve()
    if not path.is_relative_to((ROOT / "private").resolve()) or not path.is_file():
        raise ApiError(404, "not_found", "That file could not be found.")
    return path.read_bytes()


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
