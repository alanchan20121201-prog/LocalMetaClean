"""PDF metadata inspection and cleaning built on pypdf.

Tracked metadata: document information dictionary (/Info), catalog and page
XMP packets (/Metadata), incremental update sections (revision history) and
application private data (/PieceInfo). Cleaning clones the whole document
(so pages, outlines, form fields, annotations and attachments survive), then
removes those metadata entries and writes a fresh file without the previous
revision chain.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pypdf import PdfReader, PdfWriter

from .errors import CorruptedFileError, EncryptedPdfError
from .models import MetadataItem
from .risk import risk_for_field

_MAX_VALUE_LENGTH = 400
_EOF_MARKER = b"%%EOF"
_INFO_FIELDS: tuple[tuple[str, str], ...] = (
    ("/Title", "pdf.title"),
    ("/Author", "pdf.author"),
    ("/Subject", "pdf.subject"),
    ("/Keywords", "pdf.keywords"),
    ("/Creator", "pdf.creator"),
    ("/Producer", "pdf.producer"),
    ("/CreationDate", "pdf.creation_date"),
    ("/ModDate", "pdf.mod_date"),
    ("/Trapped", "pdf.trapped"),
)
_INFO_KEYS: dict[str, str] = dict(_INFO_FIELDS)

_PAGE_STRIP_KEYS = ("/Metadata", "/PieceInfo", "/LastModified")


def _clip(text: str) -> str:
    if len(text) <= _MAX_VALUE_LENGTH:
        return text
    return text[: _MAX_VALUE_LENGTH - 1] + "…"


def _item(key: str, value: str, source: str = "pdf_info") -> MetadataItem:
    return MetadataItem(key=key, value=_clip(value), risk=risk_for_field(key), source=source)


def _open_reader(path: Path) -> PdfReader:
    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            try:
                decrypted = reader.decrypt("")
            except Exception as exc:
                raise EncryptedPdfError(detail=f"{type(exc).__name__}: decrypt failed") from exc
            if not decrypted:
                raise EncryptedPdfError(detail="password required")
        # Touch the page tree so truncated or damaged files fail here.
        len(reader.pages)
    except (EncryptedPdfError, PermissionError):
        raise
    except Exception as exc:
        raise CorruptedFileError(detail=f"{type(exc).__name__}: {exc}") from exc
    return reader


def _clean_pdf_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (bytes, bytearray)):
        data = bytes(value)
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("latin-1", errors="replace")
    else:
        try:
            text = str(value)
        except Exception:  # pragma: no cover - defensive
            return ""
    return text.replace("\x00", "").strip()


def _info_items(reader: PdfReader) -> list[MetadataItem]:
    try:
        metadata = reader.metadata
    except Exception as exc:
        raise CorruptedFileError(detail=f"Info dictionary: {type(exc).__name__}: {exc}") from exc
    if metadata is None:
        return []
    try:
        entries = list(metadata.items())
    except Exception as exc:  # pragma: no cover - defensive around broken PDFs
        raise CorruptedFileError(detail=f"Info dictionary: {type(exc).__name__}: {exc}") from exc

    items: list[MetadataItem] = []
    custom: list[str] = []
    for raw_key, raw_value in entries:
        key_text = str(raw_key)
        if not key_text.startswith("/"):
            key_text = "/" + key_text
        value = _clean_pdf_text(raw_value)
        if not value:
            continue
        field_key = _INFO_KEYS.get(key_text)
        if field_key is not None:
            items.append(_item(field_key, value))
        else:
            custom.append(f"{key_text[1:]}={value}")
    if custom:
        items.append(_item("pdf.custom", "; ".join(custom)))
    return items


def _resolve(obj: Any) -> Any:
    try:
        return obj.get_object() if hasattr(obj, "get_object") else obj
    except Exception:
        return None


def _reader_root(reader: PdfReader) -> Any:
    try:
        trailer = reader.trailer
        root = trailer.get("/Root") if hasattr(trailer, "get") else trailer["/Root"]
        return _resolve(root)
    except Exception:
        return None


def _stream_size(obj: Any) -> int:
    try:
        stream = _resolve(obj)
        data = stream.get_data() if stream is not None and hasattr(stream, "get_data") else b""
        if isinstance(data, str):
            data = data.encode("utf-8")
        return len(data)
    except Exception:
        return 0


def _xmp_items(reader: PdfReader) -> list[MetadataItem]:
    root = _reader_root(reader)
    if root is None:
        return []
    try:
        present = "/Metadata" in root
    except Exception:
        return []
    if not present:
        return []
    return [_item("pdf.xmp", str(_stream_size(root["/Metadata"])), "pdf_xmp")]


def _page_xmp_items(reader: PdfReader) -> list[MetadataItem]:
    count = 0
    try:
        pages = list(reader.pages)
    except Exception:  # pragma: no cover - already validated in _open_reader
        return []
    for page in pages:
        try:
            if page.get("/Metadata") is not None:
                count += 1
        except Exception:
            continue
    if count == 0:
        return []
    return [_item("pdf.page_xmp", str(count), "pdf_xmp")]


def _piece_info_items(reader: PdfReader) -> list[MetadataItem]:
    count = 0
    root = _reader_root(reader)
    if root is not None:
        try:
            if "/PieceInfo" in root:
                count += 1
        except Exception:
            pass
    try:
        pages = list(reader.pages)
    except Exception:  # pragma: no cover
        pages = []
    for page in pages:
        try:
            if "/PieceInfo" in page:
                count += 1
        except Exception:
            continue
    if count == 0:
        return []
    return [_item("pdf.piece_info", str(count), "pdf_structure")]


def _has_previous_revision(reader: PdfReader) -> bool:
    try:
        return "/Prev" in reader.trailer
    except Exception:
        return False


def _count_eof_markers(path: Path) -> int:
    count = 0
    overlap = b""
    try:
        with path.open("rb") as handle:
            while True:
                chunk = handle.read(1024 * 1024)
                if not chunk:
                    break
                data = overlap + chunk
                count += data.count(_EOF_MARKER)
                overlap = data[-(len(_EOF_MARKER) - 1) :]
    except OSError:
        return count
    return count


def _revision_items(path: Path, reader: PdfReader) -> list[MetadataItem]:
    if not _has_previous_revision(reader):
        return []
    sections = _count_eof_markers(path)
    return [_item("pdf.revision_history", str(sections), "pdf_structure")]


def read_pdf_metadata(path: str | Path) -> tuple[MetadataItem, ...]:
    """Read the tracked metadata fields of a PDF without modifying it."""
    path = Path(path)
    reader = _open_reader(path)
    items: list[MetadataItem] = []
    items.extend(_info_items(reader))
    items.extend(_xmp_items(reader))
    items.extend(_page_xmp_items(reader))
    items.extend(_revision_items(path, reader))
    items.extend(_piece_info_items(reader))
    return tuple(items)


def _strip_page_metadata(page: Any) -> None:
    for key in _PAGE_STRIP_KEYS:
        try:
            page.pop(key, None)
        except Exception:
            continue
    try:
        annots = page.get("/Annots")
    except Exception:
        return
    if annots is None:
        return
    try:
        annots_object = _resolve(annots)
        if annots_object is None:
            return
        for annotation in list(annots_object):
            target = _resolve(annotation)
            if target is None:
                continue
            for key in ("/Metadata", "/PieceInfo"):
                try:
                    target.pop(key, None)
                except Exception:
                    continue
    except Exception:
        return


def clean_pdf(source: str | Path, destination: str | Path) -> tuple[str, ...]:
    """Write a metadata-free copy of *source* to *destination*.

    Returns a tuple of warning codes (see ``locales/*.json`` ``warnings.*``).
    """
    source = Path(source)
    destination = Path(destination)
    reader = _open_reader(source)

    try:
        writer = PdfWriter(clone_from=reader)
    except Exception as exc:
        raise CorruptedFileError(detail=f"PDF rewrite: {type(exc).__name__}: {exc}") from exc

    # Drop the whole /Info dictionary (this also removes the Producer entry
    # that pypdf would otherwise add).
    writer.metadata = None

    root = getattr(writer, "root_object", None)
    if root is None:  # pragma: no cover - older pypdf compatibility
        root = writer._root_object  # type: ignore[attr-defined]
    for key in ("/Metadata", "/PieceInfo"):
        try:
            root.pop(key, None)
        except Exception:
            continue

    try:
        pages = list(writer.pages)
    except Exception as exc:
        raise CorruptedFileError(detail=f"PDF page tree: {type(exc).__name__}: {exc}") from exc
    for page in pages:
        _strip_page_metadata(page)

    try:
        with destination.open("wb") as handle:
            writer.write(handle)
    except Exception as exc:
        raise CorruptedFileError(detail=f"PDF write: {type(exc).__name__}: {exc}") from exc
    return ("pdf_rewritten",)
