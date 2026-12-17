"""File-format detection based on file extensions.

Version 1.0 supports JPG/JPEG, PNG, WebP and PDF only. The content is checked
against the extension by the image and PDF readers themselves.
"""

from __future__ import annotations

import os
from pathlib import Path

from .errors import UnsupportedFormatError

KIND_IMAGE = "image"
KIND_PDF = "pdf"

IMAGE_EXTENSION_FORMATS: dict[str, str] = {
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".png": "PNG",
    ".webp": "WEBP",
}
PDF_EXTENSIONS: frozenset[str] = frozenset({".pdf"})


def suffix_of(path: str | os.PathLike[str]) -> str:
    return Path(path).suffix.lower()


def supported_suffixes() -> frozenset[str]:
    return frozenset(IMAGE_EXTENSION_FORMATS) | PDF_EXTENSIONS


def is_supported_path(path: str | os.PathLike[str]) -> bool:
    return suffix_of(path) in supported_suffixes()


def expected_image_format(path: str | os.PathLike[str]) -> str | None:
    return IMAGE_EXTENSION_FORMATS.get(suffix_of(path))


def detect_kind(path: str | os.PathLike[str]) -> str:
    """Return ``image`` or ``pdf`` for a supported path, else raise."""
    suffix = suffix_of(path)
    if suffix in PDF_EXTENSIONS:
        return KIND_PDF
    if suffix in IMAGE_EXTENSION_FORMATS:
        return KIND_IMAGE
    raise UnsupportedFormatError(detail=f"extension={suffix or '<none>'}")
