"""Tests for image metadata inspection, cleaning and error handling."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from core.api import clean_file, inspect_file
from core.errors import (
    AnimatedImageError,
    CorruptedFileError,
    FormatMismatchError,
    UnsupportedFormatError,
)
from core.models import RiskLevel


def _by_key(inspection) -> dict[str, object]:
    return {item.key: item for item in inspection.items}


# -------------------------------------------------------------- reading
def test_jpeg_exif_fields_are_detected(exif_jpeg) -> None:
    path = exif_jpeg()
    inspection = inspect_file(path)
    assert inspection.kind == "image"
    assert inspection.format == "JPEG"

    items = _by_key(inspection)
    assert items["exif.gps"].value == "25.033333, 121.500000"
    assert items["exif.gps"].risk is RiskLevel.HIGH
    assert items["exif.gps_altitude"].value == "12.5"
    assert items["exif.gps_altitude"].risk is RiskLevel.HIGH
    assert items["exif.gps_datetime"].value == "2024:01:02 03:04:05 UTC"
    assert items["exif.gps_processing_method"].value == "GPS"
    assert items["exif.make"].value == "Canon"
    assert items["exif.model"].value == "EOS R5"
    assert items["exif.software"].value == "TestApp 1.0"
    assert items["exif.software"].risk is RiskLevel.LOW
    assert items["exif.artist"].value == "Alice"
    assert items["exif.artist"].risk is RiskLevel.HIGH
    assert items["exif.copyright"].value == "Copyright Alice"
    assert items["exif.description"].value == "A description"
    assert items["exif.datetime"].value == "2024:01:02 03:04:05"
    assert items["exif.datetime_original"].value == "2024:01:02 03:04:05"
    assert items["exif.datetime_digitized"].value == "2024:01:02 03:04:06"
    assert items["exif.user_comment"].value == "a private note"
    assert items["exif.camera_owner_name"].value == "Alice Owner"
    assert items["exif.camera_owner_name"].risk is RiskLevel.HIGH
    assert items["exif.body_serial_number"].value == "BODY-999"
    assert items["exif.lens_serial_number"].value == "LENS-777"
    assert items["exif.lens_make"].value == "Canon"
    assert items["exif.lens_model"].value == "RF 24-70"
    assert items["exif.image_unique_id"].value == "unique-id-123"
    assert items["exif.host_computer"].value == "ALICE-PC"
    assert items["exif.xp_author"].value == "Bob XP"
    assert items["exif.maker_note"].value == str(len(b"makernote-bytes"))
    assert "exif.other" not in items
    assert inspection.summary.high >= 8
    assert inspection.summary.highest is RiskLevel.HIGH


def test_jpeg_without_metadata_has_no_fields(exif_jpeg) -> None:
    path = exif_jpeg(with_exif=False)
    inspection = inspect_file(path)
    assert inspection.items == ()
    assert inspection.summary.total == 0
    assert inspection.summary.highest is None


def test_png_text_fields_are_detected(png_image) -> None:
    path = png_image()
    inspection = inspect_file(path)
    assert inspection.format == "PNG"
    items = _by_key(inspection)
    assert items["png.author"].value == "Alice"
    assert items["png.author"].risk is RiskLevel.HIGH
    assert items["png.software"].value == "TestApp"
    assert items["png.software"].risk is RiskLevel.LOW
    assert items["png.copyright"].value == "Copyright Alice"
    assert "Comment: hello 世界" in items["png.text_other"].value
    assert items["png.text_other"].risk is RiskLevel.MEDIUM
    assert "image.xmp" not in items


def test_png_xmp_and_exif_are_detected(png_image) -> None:
    path = png_image(with_exif=True, with_xmp=True)
    items = _by_key(inspect_file(path))
    assert "image.xmp" in items
    assert items["image.xmp"].risk is RiskLevel.HIGH
    assert int(items["image.xmp"].value) == len("<x:xmpmeta xmlns:x='adobe:ns:meta/'/>")
    assert items["exif.gps"].risk is RiskLevel.HIGH
    assert items["exif.artist"].value == "Alice"


def test_webp_exif_is_detected(webp_image) -> None:
    path = webp_image()
    inspection = inspect_file(path)
    assert inspection.format == "WEBP"
    items = _by_key(inspection)
    assert items["exif.gps"].value == "25.033333, 121.500000"
    assert items["exif.artist"].risk is RiskLevel.HIGH


def test_jpeg_comment_is_detected(exif_jpeg) -> None:
    path = exif_jpeg(with_exif=False)
    data = path.read_bytes()
    payload = b"a secret comment"
    segment = b"\xff\xfe" + (len(payload) + 2).to_bytes(2, "big") + payload
    path.write_bytes(data[:2] + segment + data[2:])

    items = _by_key(inspect_file(path))
    assert items["jpeg.comment"].value == "a secret comment"
    assert items["jpeg.comment"].risk is RiskLevel.MEDIUM


def test_unknown_exif_tags_are_grouped_as_other(exif_jpeg) -> None:
    path = exif_jpeg(with_exif=False)
    exif = Image.Exif()
    exif[0x010F] = "Canon"
    exif[0xC4A5] = b"icc-profile"
    Image.new("RGB", (10, 10), (1, 2, 3)).save(path, exif=exif)

    items = _by_key(inspect_file(path))
    assert "exif.other" in items
    assert "PrintImageMatching" in items["exif.other"].value
    assert items["exif.other"].risk is RiskLevel.MEDIUM


# -------------------------------------------------------------- cleaning
def test_clean_jpeg_removes_all_metadata_and_keeps_original(exif_jpeg, tmp_path: Path) -> None:
    path = exif_jpeg()
    original = path.read_bytes()
    before = inspect_file(path)

    result = clean_file(path, tmp_path / "out")

    assert result.output == tmp_path / "out" / "photo_clean.jpg"
    assert result.output.is_file()
    assert result.source == path
    assert result.removed_count == len(before.items)
    assert result.remaining_count == 0
    assert result.remaining == ()
    assert "jpeg_reencoded" in result.warnings
    assert path.read_bytes() == original
    assert inspect_file(result.output).items == ()

    with Image.open(result.output) as img:
        assert img.size == (48, 32)
        assert len(img.getexif()) == 0


def test_clean_jpeg_reports_removed_field_keys(exif_jpeg, tmp_path: Path) -> None:
    path = exif_jpeg()
    result = clean_file(path, tmp_path / "out")
    removed_keys = {item.key for item in result.removed}
    assert {
        "exif.gps",
        "exif.artist",
        "exif.model",
        "exif.body_serial_number",
        "exif.xp_author",
    } <= removed_keys


def test_icc_profile_is_reported_and_retained(exif_jpeg, tmp_path: Path) -> None:
    icc = bytes(range(128))
    path = exif_jpeg(icc=icc)
    before = _by_key(inspect_file(path))
    assert before["image.icc_profile"].value == "128"
    assert before["image.icc_profile"].risk is RiskLevel.LOW

    result = clean_file(path, tmp_path / "out")

    assert [item.key for item in result.remaining] == ["image.icc_profile"]
    assert "image.icc_profile" not in {item.key for item in result.removed}
    assert "icc_profile_retained" in result.warnings
    with Image.open(result.output) as img:
        assert img.info.get("icc_profile") == icc


def test_jpeg_orientation_is_applied_to_pixels(exif_jpeg, tmp_path: Path) -> None:
    path = exif_jpeg(orientation=6)
    with Image.open(path) as img:
        assert img.size == (48, 32)

    result = clean_file(path, tmp_path / "out")

    with Image.open(result.output) as img:
        assert img.size == (32, 48)
        assert 0x0112 not in img.getexif()


def test_clean_png_removes_text_and_keeps_alpha(png_image, tmp_path: Path) -> None:
    path = png_image()
    original = path.read_bytes()
    result = clean_file(path, tmp_path / "out")

    assert result.remaining == ()
    assert result.removed_count > 0
    assert path.read_bytes() == original
    assert inspect_file(result.output).items == ()

    with Image.open(result.output) as img:
        assert img.mode == "RGBA"
        assert img.getpixel((0, 0)) == (255, 0, 0, 128)
        assert getattr(img, "text", {}) == {}


def test_clean_png_with_palette_transparency(tmp_path: Path) -> None:
    path = tmp_path / "palette.png"
    img = Image.new("P", (4, 4), 0)
    img.putpalette([255, 0, 0, 0, 255, 0] + [0] * 762)
    img.putpixel((0, 0), 1)
    img.save(path, transparency=0)

    result = clean_file(path, tmp_path / "out")

    with Image.open(result.output) as cleaned:
        assert cleaned.mode == "RGBA"
        assert cleaned.getpixel((0, 0))[3] == 255
        assert cleaned.getpixel((1, 1))[3] == 0


def test_clean_png_removes_exif_and_xmp(png_image, tmp_path: Path) -> None:
    path = png_image(with_exif=True, with_xmp=True)
    result = clean_file(path, tmp_path / "out")
    assert result.remaining == ()
    assert inspect_file(result.output).items == ()
    with Image.open(result.output) as img:
        assert len(img.getexif()) == 0
        assert getattr(img, "text", {}) == {}


def test_clean_webp_removes_metadata(webp_image, tmp_path: Path) -> None:
    path = webp_image()
    result = clean_file(path, tmp_path / "out")
    assert result.remaining == ()
    assert "webp_reencoded" in result.warnings
    with Image.open(result.output) as img:
        assert len(img.getexif()) == 0
    assert inspect_file(result.output).items == ()


def test_clean_lossless_webp_stays_lossless(webp_image, tmp_path: Path) -> None:
    path = webp_image(lossless=True)
    result = clean_file(path, tmp_path / "out")
    header = result.output.read_bytes()[:16]
    assert b"VP8L" in header


def test_clean_jpeg_removes_comment(exif_jpeg, tmp_path: Path) -> None:
    path = exif_jpeg(with_exif=False)
    data = path.read_bytes()
    payload = b"comment to remove"
    segment = b"\xff\xfe" + (len(payload) + 2).to_bytes(2, "big") + payload
    path.write_bytes(data[:2] + segment + data[2:])
    assert "jpeg.comment" in _by_key(inspect_file(path))

    result = clean_file(path, tmp_path / "out")

    assert inspect_file(result.output).items == ()
    assert b"comment to remove" not in result.output.read_bytes()


def test_chinese_paths_work(exif_jpeg, png_image, tmp_path: Path) -> None:
    jpeg_path = exif_jpeg("相片 測試/我的 照片.jpg")
    png_path = png_image("圖片/透明 圖.png")

    jpeg_result = clean_file(jpeg_path, tmp_path / "輸出 資料夾")
    png_result = clean_file(png_path, tmp_path / "輸出 資料夾")

    assert jpeg_result.output.name == "我的 照片_clean.jpg"
    assert png_result.output.name == "透明 圖_clean.png"
    assert jpeg_result.output.is_file()
    assert png_result.output.is_file()


# ---------------------------------------------------------------- errors
def test_corrupted_image_raises_clear_error(tmp_path: Path) -> None:
    path = tmp_path / "broken.jpg"
    path.write_bytes(b"this is not an image")
    with pytest.raises(CorruptedFileError) as error:
        inspect_file(path)
    assert error.value.code == "corrupted_file"
    with pytest.raises(CorruptedFileError):
        clean_file(path, tmp_path / "out")


def test_truncated_jpeg_is_reported_as_corrupted(exif_jpeg) -> None:
    path = exif_jpeg()
    data = path.read_bytes()
    path.write_bytes(data[: len(data) * 2 // 3])
    with pytest.raises(CorruptedFileError):
        inspect_file(path)


@pytest.mark.parametrize("suffix", [".heic", ".gif", ".txt", ".docx", ".mp4", ""])
def test_unsupported_extensions_raise_unsupported_format(tmp_path: Path, suffix: str) -> None:
    path = tmp_path / f"file{suffix}"
    path.write_bytes(b"content")
    with pytest.raises(UnsupportedFormatError) as error:
        inspect_file(path)
    assert error.value.code == "unsupported_format"
    with pytest.raises(UnsupportedFormatError):
        clean_file(path, tmp_path / "out")


def test_format_mismatch_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "actually_png.jpg"
    Image.new("RGB", (10, 10), (1, 2, 3)).save(path, format="PNG")
    with pytest.raises(FormatMismatchError) as error:
        inspect_file(path)
    assert error.value.code == "format_mismatch"


def test_animated_webp_is_rejected(tmp_path: Path) -> None:
    frames = [Image.new("RGB", (10, 10), (index * 60, 0, 0)) for index in range(3)]
    path = tmp_path / "animated.webp"
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=100, loop=0)
    with pytest.raises(AnimatedImageError) as error:
        inspect_file(path)
    assert error.value.code == "animated_image_unsupported"


def test_missing_file_raises_file_not_found(tmp_path: Path) -> None:
    from core.errors import InputNotFoundError

    with pytest.raises(InputNotFoundError):
        inspect_file(tmp_path / "missing.jpg")
