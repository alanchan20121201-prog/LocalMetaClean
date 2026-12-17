"""Tests for PDF metadata inspection, cleaning and error handling."""

from __future__ import annotations

from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from core.api import clean_file, inspect_file
from core.errors import CorruptedFileError, EncryptedPdfError
from core.models import RiskLevel
from tests.conftest import XMP_BYTES, append_incremental_update


def _by_key(inspection) -> dict[str, object]:
    return {item.key: item for item in inspection.items}


def _write_blank_pdf(path: Path, *, metadata: dict[str, str] | None = None) -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    if metadata:
        writer.add_metadata(metadata)
    with path.open("wb") as handle:
        writer.write(handle)


# -------------------------------------------------------------- reading
def test_pdf_info_fields_are_detected(pdf_document) -> None:
    path = pdf_document()
    inspection = inspect_file(path)
    assert inspection.kind == "pdf"
    assert inspection.format == "PDF"

    items = _by_key(inspection)
    assert items["pdf.title"].value == "Quarterly report"
    assert items["pdf.title"].risk is RiskLevel.MEDIUM
    assert items["pdf.author"].value == "Alice"
    assert items["pdf.author"].risk is RiskLevel.HIGH
    assert items["pdf.subject"].value == "Internal"
    assert items["pdf.keywords"].value == "secret, plan"
    assert items["pdf.creator"].value == "WriterApp"
    assert items["pdf.creator"].risk is RiskLevel.LOW
    assert items["pdf.producer"].value == "ProducerApp"
    assert items["pdf.producer"].risk is RiskLevel.LOW
    assert items["pdf.creation_date"].value == "D:20240101000000Z"
    assert items["pdf.mod_date"].value == "D:20240102000000Z"
    assert "Company=ACME Ltd" in items["pdf.custom"].value
    assert items["pdf.custom"].risk is RiskLevel.HIGH
    assert "pdf.xmp" not in items
    assert "pdf.revision_history" not in items


def test_pdf_xmp_packet_is_detected(pdf_document) -> None:
    path = pdf_document(xmp=True)
    items = _by_key(inspect_file(path))
    assert items["pdf.xmp"].risk is RiskLevel.HIGH
    assert int(items["pdf.xmp"].value) == len(XMP_BYTES)


def test_pdf_page_xmp_is_detected(tmp_path: Path) -> None:
    path = tmp_path / "page_metadata.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.metadata = None
    stream = DecodedStreamObject()
    stream.set_data(XMP_BYTES)
    stream[NameObject("/Type")] = NameObject("/Metadata")
    stream[NameObject("/Subtype")] = NameObject("/XML")
    reference = writer._add_object(stream)
    writer.pages[0][NameObject("/Metadata")] = reference
    with path.open("wb") as handle:
        writer.write(handle)

    items = _by_key(inspect_file(path))
    assert items["pdf.page_xmp"].value == "1"
    assert items["pdf.page_xmp"].risk is RiskLevel.HIGH


def test_pdf_piece_info_is_detected(tmp_path: Path) -> None:
    path = tmp_path / "piece_info.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.metadata = None
    writer._root_object[NameObject("/PieceInfo")] = DictionaryObject(
        {NameObject("/App"): DictionaryObject()}
    )
    with path.open("wb") as handle:
        writer.write(handle)

    items = _by_key(inspect_file(path))
    assert items["pdf.piece_info"].value == "1"
    assert items["pdf.piece_info"].risk is RiskLevel.HIGH


def test_pdf_incremental_revision_is_detected(tmp_path: Path) -> None:
    path = tmp_path / "incremental.pdf"
    _write_blank_pdf(path, metadata={"/Title": "Original", "/Author": "Alice"})
    append_incremental_update(path, author="Eve")

    inspection = inspect_file(path)
    items = _by_key(inspection)
    assert items["pdf.revision_history"].risk is RiskLevel.HIGH
    assert int(items["pdf.revision_history"].value) >= 2
    assert items["pdf.author"].value == "Eve"
    assert items["pdf.title"].value == "Incremental Title"


def test_pdf_without_metadata_is_empty(tmp_path: Path) -> None:
    path = tmp_path / "plain.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.metadata = None
    with path.open("wb") as handle:
        writer.write(handle)

    inspection = inspect_file(path)
    assert inspection.items == ()


# -------------------------------------------------------------- cleaning
def test_clean_pdf_removes_info_and_keeps_pages(pdf_document, tmp_path: Path) -> None:
    path = pdf_document(pages=3)
    original = path.read_bytes()
    before = inspect_file(path)

    result = clean_file(path, tmp_path / "out")

    assert result.output == tmp_path / "out" / "document_clean.pdf"
    assert result.removed_count == len(before.items)
    assert result.remaining == ()
    assert "pdf_rewritten" in result.warnings
    assert path.read_bytes() == original
    assert inspect_file(result.output).items == ()

    reader = PdfReader(str(result.output))
    assert reader.metadata is None
    assert len(reader.pages) == 3
    assert "%%EOF" in result.output.read_text(encoding="latin-1")


def test_clean_pdf_removes_xmp(pdf_document, tmp_path: Path) -> None:
    path = pdf_document(xmp=True)
    before = inspect_file(path)
    assert {item.key for item in before.items} >= {"pdf.xmp", "pdf.author"}

    result = clean_file(path, tmp_path / "out")

    assert inspect_file(result.output).items == ()
    reader = PdfReader(str(result.output))
    assert reader.xmp_metadata is None
    assert "/Metadata" not in reader.trailer["/Root"]
    assert reader.metadata is None


def test_clean_pdf_removes_page_xmp(tmp_path: Path) -> None:
    path = tmp_path / "page_metadata.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.metadata = None
    stream = DecodedStreamObject()
    stream.set_data(XMP_BYTES)
    stream[NameObject("/Type")] = NameObject("/Metadata")
    ref = writer._add_object(stream)
    writer.pages[0][NameObject("/Metadata")] = ref
    with path.open("wb") as handle:
        writer.write(handle)

    result = clean_file(path, tmp_path / "out")

    assert result.remaining == ()
    reader = PdfReader(str(result.output))
    assert reader.pages[0].get("/Metadata") is None


def test_clean_pdf_removes_piece_info(tmp_path: Path) -> None:
    path = tmp_path / "piece_info.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.metadata = None
    writer._root_object[NameObject("/PieceInfo")] = DictionaryObject(
        {NameObject("/App"): DictionaryObject()}
    )
    with path.open("wb") as handle:
        writer.write(handle)

    result = clean_file(path, tmp_path / "out")

    assert result.remaining == ()
    reader = PdfReader(str(result.output))
    assert "/PieceInfo" not in reader.trailer["/Root"]


def test_clean_pdf_removes_revision_history(tmp_path: Path) -> None:
    path = tmp_path / "incremental.pdf"
    _write_blank_pdf(path, metadata={"/Title": "Original", "/Author": "Alice"})
    append_incremental_update(path, author="Eve")
    before = inspect_file(path)
    assert "pdf.revision_history" in {item.key for item in before.items}

    result = clean_file(path, tmp_path / "out")

    data = result.output.read_bytes()
    assert data.count(b"%%EOF") == 1
    reader = PdfReader(str(result.output))
    assert "/Prev" not in reader.trailer
    assert reader.metadata is None
    assert inspect_file(result.output).items == ()


def test_clean_pdf_without_metadata_changes_nothing_tracked(tmp_path: Path) -> None:
    path = tmp_path / "plain.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.metadata = None
    with path.open("wb") as handle:
        writer.write(handle)

    result = clean_file(path, tmp_path / "out")

    assert result.removed_count == 0
    assert result.remaining_count == 0
    assert result.output.is_file()
    assert "pdf_rewritten" in result.warnings


def test_clean_pdf_preserves_outline(pdf_document, tmp_path: Path) -> None:
    path = pdf_document(with_outline=True)
    result = clean_file(path, tmp_path / "out")
    reader = PdfReader(str(result.output))
    titles = [item.title for item in reader.outline if hasattr(item, "title")]
    assert "Chapter 1" in titles


# ---------------------------------------------------------------- errors
def test_encrypted_pdf_requires_password(tmp_path: Path) -> None:
    path = tmp_path / "encrypted.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.add_metadata({"/Author": "Alice"})
    writer.encrypt("secret-password")
    with path.open("wb") as handle:
        writer.write(handle)

    with pytest.raises(EncryptedPdfError) as error:
        inspect_file(path)
    assert error.value.code == "encrypted_pdf"
    with pytest.raises(EncryptedPdfError):
        clean_file(path, tmp_path / "out")


def test_corrupted_pdf_raises_clear_error(tmp_path: Path) -> None:
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"%PDF-1.4\nthis is not really a pdf")
    with pytest.raises(CorruptedFileError) as error:
        inspect_file(path)
    assert error.value.code == "corrupted_file"
    with pytest.raises(CorruptedFileError):
        clean_file(path, tmp_path / "out")
