"""Image metadata inspection and cleaning built on Pillow.

Supported formats: JPEG (.jpg/.jpeg), PNG and WebP (static images only).
Cleaning re-encodes the pixels without any metadata: EXIF, XMP, PNG text
chunks and JPEG comments are dropped, the EXIF orientation is applied to the
pixels, and the ICC colour profile (not identifying) is kept.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image, ImageOps, UnidentifiedImageError

from .errors import (
    AnimatedImageError,
    CorruptedFileError,
    FormatMismatchError,
    UnsupportedFormatError,
)
from .exif import extract_exif_items
from .formats import expected_image_format
from .models import MetadataItem
from .risk import risk_for_field

_SUPPORTED_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})
_PNG_XMP_KEY = "XML:com.adobe.xmp"
_ORIENTATION_TAG = 0x0112
_MAX_VALUE_LENGTH = 400


def _clip(text: str) -> str:
    if len(text) <= _MAX_VALUE_LENGTH:
        return text
    return text[: _MAX_VALUE_LENGTH - 1] + "…"


def _decode_text(value: Any) -> str:
    if isinstance(value, bytes):
        try:
            text = value.decode("utf-8")
        except UnicodeDecodeError:
            text = value.decode("latin-1", errors="replace")
        return text.replace("\x00", " ").strip()
    return str(value).replace("\x00", " ").strip()


def _load_image(path: Path) -> Image.Image:
    """Open, validate and fully decode an image, or raise a MetaCleanError."""
    expected = expected_image_format(path)
    try:
        img = Image.open(path)
    except UnidentifiedImageError as exc:
        raise CorruptedFileError(detail=f"{type(exc).__name__}: {exc}") from exc
    except Image.DecompressionBombError as exc:
        raise CorruptedFileError(detail=f"{type(exc).__name__}: {exc}") from exc
    except PermissionError:
        raise
    except (OSError, ValueError) as exc:
        raise CorruptedFileError(detail=f"{type(exc).__name__}: {exc}") from exc

    try:
        fmt = img.format or ""
        if fmt not in _SUPPORTED_FORMATS:
            raise UnsupportedFormatError(detail=f"detected_format={fmt or 'unknown'}")
        if expected is not None and fmt != expected:
            raise FormatMismatchError(detail=f"extension={path.suffix.lower()} detected={fmt}")
        frames = getattr(img, "n_frames", 1)
        if getattr(img, "is_animated", False) or frames > 1:
            raise AnimatedImageError(detail=f"format={fmt} frames={frames}")
        img.load()
    except (UnsupportedFormatError, FormatMismatchError, AnimatedImageError):
        img.close()
        raise
    except Image.DecompressionBombError as exc:
        img.close()
        raise CorruptedFileError(detail=f"{type(exc).__name__}: {exc}") from exc
    except (OSError, SyntaxError, ValueError, EOFError) as exc:
        img.close()
        raise CorruptedFileError(detail=f"{type(exc).__name__}: {exc}") from exc
    return img


def _exif_items(img: Image.Image) -> list[MetadataItem]:
    try:
        return extract_exif_items(img.getexif())
    except Exception as exc:  # Pillow raises assorted errors on malformed EXIF
        raise CorruptedFileError(detail=f"EXIF: {type(exc).__name__}: {exc}") from exc


def _xmp_payload(img: Image.Image) -> bytes | str | None:
    payload = img.info.get("xmp")
    if payload:
        return payload if isinstance(payload, (bytes, str)) else str(payload)
    text = getattr(img, "text", None)
    if isinstance(text, dict):
        for key in (_PNG_XMP_KEY, "xmp", "XMP"):
            value = text.get(key)
            if value:
                return value if isinstance(value, (bytes, str)) else str(value)
    for key in (_PNG_XMP_KEY, "xmp"):
        value = img.info.get(key)
        if value:
            return value if isinstance(value, (bytes, str)) else str(value)
    return None


def _xmp_items(img: Image.Image) -> list[MetadataItem]:
    payload = _xmp_payload(img)
    if not payload:
        return []
    size = len(payload) if isinstance(payload, bytes) else len(payload.encode("utf-8"))
    return [
        MetadataItem(
            key="image.xmp",
            value=str(size),
            risk=risk_for_field("image.xmp"),
            source="xmp",
        )
    ]


def _icc_items(img: Image.Image) -> list[MetadataItem]:
    icc = img.info.get("icc_profile")
    if isinstance(icc, (bytes, bytearray)) and icc:
        return [
            MetadataItem(
                key="image.icc_profile",
                value=str(len(icc)),
                risk=risk_for_field("image.icc_profile"),
                source="icc",
            )
        ]
    return []


def _jpeg_comment_items(img: Image.Image) -> list[MetadataItem]:
    if img.format != "JPEG":
        return []
    comment = img.info.get("comment")
    if not comment:
        return []
    text = _decode_text(comment)
    if not text:
        return []
    return [
        MetadataItem(
            key="jpeg.comment",
            value=_clip(text),
            risk=risk_for_field("jpeg.comment"),
            source="jpeg_comment",
        )
    ]


_PNG_KNOWN_AUTHOR_KEYS = frozenset({"author", "artist"})
_PNG_KNOWN_COPYRIGHT_KEYS = frozenset({"copyright"})
_PNG_KNOWN_SOFTWARE_KEYS = frozenset({"software"})


def _png_text_items(img: Image.Image) -> list[MetadataItem]:
    if img.format != "PNG":
        return []
    text = getattr(img, "text", None)
    if not isinstance(text, dict):
        return []
    items: list[MetadataItem] = []
    others: list[str] = []
    for key, raw in text.items():
        if key == _PNG_XMP_KEY:
            continue
        value = _decode_text(raw)
        if not value:
            continue
        lowered = str(key).lower()
        if lowered in _PNG_KNOWN_AUTHOR_KEYS:
            key_name = "png.author"
        elif lowered in _PNG_KNOWN_COPYRIGHT_KEYS:
            key_name = "png.copyright"
        elif lowered in _PNG_KNOWN_SOFTWARE_KEYS:
            key_name = "png.software"
        else:
            others.append(f"{key}: {value}")
            continue
        items.append(
            MetadataItem(
                key=key_name,
                value=_clip(value),
                risk=risk_for_field(key_name),
                source="png_text",
            )
        )
    if others:
        items.append(
            MetadataItem(
                key="png.text_other",
                value=_clip("; ".join(others)),
                risk=risk_for_field("png.text_other"),
                source="png_text",
            )
        )
    return items


def read_image_metadata(path: str | Path) -> tuple[MetadataItem, ...]:
    """Read the tracked metadata fields of an image without modifying it."""
    path = Path(path)
    img = _load_image(path)
    try:
        items: list[MetadataItem] = []
        items.extend(_exif_items(img))
        items.extend(_png_text_items(img))
        items.extend(_xmp_items(img))
        items.extend(_jpeg_comment_items(img))
        items.extend(_icc_items(img))
        return tuple(items)
    finally:
        img.close()


def _is_lossless_webp(path: Path) -> bool:
    """Return True when the first image chunk of a WebP file is ``VP8L``."""
    try:
        with path.open("rb") as handle:
            header = handle.read(12)
            if len(header) < 12 or header[:4] != b"RIFF" or header[8:12] != b"WEBP":
                return False
            while True:
                chunk = handle.read(8)
                if len(chunk) < 8:
                    return False
                fourcc = chunk[:4]
                size = int.from_bytes(chunk[4:8], "little")
                if fourcc == b"VP8L":
                    return True
                if fourcc == b"VP8 ":
                    return False
                handle.seek(size + (size & 1), 1)
    except OSError:
        return False


def _valid_dpi(value: Any) -> tuple[float, float] | None:
    try:
        if isinstance(value, (tuple, list)) and len(value) == 2:
            return (float(value[0]), float(value[1]))
    except (TypeError, ValueError):
        return None
    return None


def clean_image(source: str | Path, destination: str | Path) -> tuple[str, ...]:
    """Write a metadata-free copy of *source* to *destination*.

    Returns a tuple of warning codes (see ``locales/*.json`` ``warnings.*``).
    """
    source = Path(source)
    destination = Path(destination)
    img = _load_image(source)
    try:
        fmt = img.format or ""
        warnings: list[str] = []
        icc = img.info.get("icc_profile")
        if not isinstance(icc, (bytes, bytearray)) or not icc:
            icc = None
        dpi = _valid_dpi(img.info.get("dpi"))
        lossless_webp = _is_lossless_webp(source) if fmt == "WEBP" else False

        if fmt == "JPEG":
            warnings.append("jpeg_reencoded")
        elif fmt == "WEBP":
            warnings.append("webp_reencoded")
        if icc is not None:
            warnings.append("icc_profile_retained")

        # Keep the visual effect of PNG transparency after the info dict is cleared.
        if fmt == "PNG" and "transparency" in img.info:
            if img.mode in ("P", "RGB"):
                img = img.convert("RGBA")
            elif img.mode == "L":
                img = img.convert("LA")

        try:
            orientation = img.getexif().get(_ORIENTATION_TAG)
        except Exception:
            orientation = None
        if orientation not in (None, 1):
            ImageOps.exif_transpose(img, in_place=True)

        img.load()
        # Everything Pillow would otherwise copy into the output (EXIF, XMP,
        # PNG text chunks, JPEG comment, ...) lives in ``img.info``.
        img.info.clear()

        save_kwargs: dict[str, Any] = {}
        if icc is not None:
            save_kwargs["icc_profile"] = bytes(icc)
        if fmt in ("JPEG", "PNG") and dpi is not None:
            save_kwargs["dpi"] = dpi
        if fmt == "JPEG":
            # Reuse the original JPEG quantization tables and subsampling.
            save_kwargs["quality"] = "keep"
        elif fmt == "WEBP":
            if lossless_webp:
                save_kwargs["lossless"] = True
            else:
                save_kwargs["quality"] = 95

        img.save(destination, format=fmt, **save_kwargs)
        return tuple(warnings)
    finally:
        img.close()
