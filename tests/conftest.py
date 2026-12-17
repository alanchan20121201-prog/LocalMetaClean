"""Shared fixtures and sample-file builders for the test-suite."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from PIL import Image, PngImagePlugin
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOCALES_DIR = PROJECT_ROOT / "locales"

XMP_BYTES = (
    b'<?xpacket begin="\xef\xbb\xbf" id="W5M0MpCehiHzreSzNTczkc9d"?>'
    b'<x:xmpmeta xmlns:x="adobe:ns:meta/">'
    b'<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
    b'<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">'
    b"<dc:creator><rdf:Seq><rdf:li>Alice</rdf:li></rdf:Seq></dc:creator>"
    b'</rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end="w"?>'
)


def build_exif(
    *,
    with_gps: bool = True,
    with_owner: bool = True,
    orientation: int | None = None,
) -> Image.Exif:
    """Return a rich EXIF block that exercises every tracked field group."""
    exif = Image.Exif()
    exif[0x010E] = "A description"
    exif[0x010F] = "Canon"
    exif[0x0110] = "EOS R5"
    exif[0x0131] = "TestApp 1.0"
    exif[0x0132] = "2024:01:02 03:04:05"
    exif[0x013B] = "Alice"
    exif[0x013C] = "ALICE-PC"
    exif[0x8298] = "Copyright Alice"
    exif[0x9C9D] = "Bob XP".encode("utf-16-le")
    if orientation is not None:
        exif[0x0112] = orientation

    exif_ifd = exif.get_ifd(0x8769)
    exif_ifd[0x9003] = "2024:01:02 03:04:05"
    exif_ifd[0x9004] = "2024:01:02 03:04:06"
    exif_ifd[0x927C] = b"makernote-bytes"
    exif_ifd[0x9286] = b"ASCII\x00\x00\x00a private note"
    exif_ifd[0xA420] = "unique-id-123"
    if with_owner:
        exif_ifd[0xA430] = "Alice Owner"
        exif_ifd[0xA431] = "BODY-999"
        exif_ifd[0xA433] = "Canon"
        exif_ifd[0xA434] = "RF 24-70"
        exif_ifd[0xA435] = "LENS-777"

    if with_gps:
        gps = exif.get_ifd(0x8825)
        gps[1] = "N"
        gps[2] = (25.0, 2.0, 0.0)
        gps[3] = "E"
        gps[4] = (121.0, 30.0, 0.0)
        gps[5] = 0
        gps[6] = 12.5
        gps[7] = (3.0, 4.0, 5.0)
        gps[27] = b"ASCII\x00\x00\x00GPS"
        gps[29] = "2024:01:02"
    return exif


@pytest.fixture
def exif_jpeg(tmp_path):
    """Factory for JPEG files with rich EXIF metadata."""

    def factory(
        name: str = "photo.jpg",
        *,
        orientation: int | None = None,
        icc: bytes | None = None,
        with_exif: bool = True,
    ) -> Path:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        kwargs: dict[str, object] = {"quality": 95}
        if with_exif:
            kwargs["exif"] = build_exif(orientation=orientation)
        if icc:
            kwargs["icc_profile"] = icc
        Image.new("RGB", (48, 32), (12, 34, 56)).save(path, **kwargs)
        return path

    return factory


@pytest.fixture
def png_image(tmp_path):
    """Factory for PNG files with text chunks, optional alpha/EXIF/XMP."""

    def factory(
        name: str = "image.png",
        *,
        alpha: bool = True,
        with_text: bool = True,
        with_exif: bool = False,
        with_xmp: bool = False,
    ) -> Path:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        info = PngImagePlugin.PngInfo()
        if with_text:
            info.add_text("Author", "Alice")
            info.add_text("Software", "TestApp")
            info.add_text("Copyright", "Copyright Alice")
            info.add_text("Comment", "hello 世界")
        if with_xmp:
            info.add_itxt("XML:com.adobe.xmp", "<x:xmpmeta xmlns:x='adobe:ns:meta/'/>")
        mode = "RGBA" if alpha else "RGB"
        img = Image.new(mode, (24, 24), (255, 0, 0, 128) if alpha else (255, 0, 0))
        kwargs: dict[str, object] = {"pnginfo": info}
        if with_exif:
            kwargs["exif"] = build_exif()
        img.save(path, **kwargs)
        return path

    return factory


@pytest.fixture
def webp_image(tmp_path):
    """Factory for WebP files with EXIF metadata."""

    def factory(
        name: str = "image.webp",
        *,
        with_exif: bool = True,
        lossless: bool = False,
    ) -> Path:
        path = tmp_path / name
        kwargs: dict[str, object] = {"lossless": True} if lossless else {"quality": 90}
        if with_exif:
            kwargs["exif"] = build_exif()
        Image.new("RGB", (32, 24), (1, 2, 3)).save(path, **kwargs)
        return path

    return factory


def _attach_xmp(writer: PdfWriter) -> None:
    stream = DecodedStreamObject()
    stream.set_data(XMP_BYTES)
    stream[NameObject("/Type")] = NameObject("/Metadata")
    stream[NameObject("/Subtype")] = NameObject("/XML")
    reference = writer._add_object(stream)
    writer._root_object[NameObject("/Metadata")] = reference


@pytest.fixture
def pdf_document(tmp_path):
    """Factory for PDF files with optional /Info metadata and XMP."""

    def factory(
        name: str = "document.pdf",
        *,
        metadata: bool = True,
        xmp: bool = False,
        pages: int = 2,
        with_outline: bool = False,
    ) -> Path:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        writer = PdfWriter()
        for _ in range(pages):
            writer.add_blank_page(width=200, height=200)
        if with_outline:
            writer.add_outline_item(title="Chapter 1", page_number=0)
        if metadata:
            writer.add_metadata(
                {
                    "/Title": "Quarterly report",
                    "/Author": "Alice",
                    "/Subject": "Internal",
                    "/Keywords": "secret, plan",
                    "/Creator": "WriterApp",
                    "/Producer": "ProducerApp",
                    "/CreationDate": "D:20240101000000Z",
                    "/ModDate": "D:20240102000000Z",
                    "/Company": "ACME Ltd",
                }
            )
        if xmp:
            _attach_xmp(writer)
        with path.open("wb") as handle:
            writer.write(handle)
        return path

    return factory


def append_incremental_update(path: Path, author: str = "Eve") -> None:
    """Append a real incremental update section (new /Info) to a PDF file."""
    data = path.read_bytes()
    match = re.search(rb"startxref\s+(\d+)\s+%%EOF", data)
    assert match is not None, "fixture PDF has no startxref"
    old_xref = int(match.group(1))
    trailer_text = data[old_xref:]
    size_match = re.search(rb"/Size\s+(\d+)", trailer_text)
    root_match = re.search(rb"/Root\s+(\d+)\s+(\d+)\s+R", trailer_text)
    assert size_match is not None and root_match is not None
    old_size = int(size_match.group(1))
    new_object = old_size
    new_size = old_size + 1

    prefix = b"\n"
    body = (
        f"{new_object} 0 obj\n"
        f"<< /Title (Incremental Title) /Author ({author}) >>\n"
        "endobj\n"
    ).encode("latin-1")
    object_offset = len(data) + len(prefix)
    xref_offset = object_offset + len(body)
    root_ref = f"{root_match.group(1).decode()} {root_match.group(2).decode()} R"
    xref = (
        f"xref\n{new_object} 1\n{object_offset:010d} 00000 n \n"
        "trailer\n"
        f"<< /Size {new_size} /Root {root_ref} /Info {new_object} 0 R /Prev {old_xref} >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode("latin-1")
    path.write_bytes(data + prefix + body + xref)
