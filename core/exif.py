"""EXIF decoding helpers.

Only pure functions over a Pillow ``Exif`` object live here. The caller
(``core.image``) opens the file, so this module never touches the disk.

The field list is a curated set of common privacy-relevant EXIF tags. Any
other non-technical tag is surfaced through the single ``exif.other`` field
so unusual data is still visible; technical tags (exposure, resolution, ...)
are ignored for display because they are removed anyway when cleaning.
"""

from __future__ import annotations

from typing import Any

from PIL import ExifTags

from .models import MetadataItem
from .risk import risk_for_field

_EXIF_IFD = 0x8769
_GPS_IFD = 0x8825

#: (EXIF tag, field key) pairs read from IFD0.
_BASE_TAGS: tuple[tuple[int, str], ...] = (
    (0x010E, "exif.description"),
    (0x010F, "exif.make"),
    (0x0110, "exif.model"),
    (0x0131, "exif.software"),
    (0x0132, "exif.datetime"),
    (0x013B, "exif.artist"),
    (0x013C, "exif.host_computer"),
    (0x8298, "exif.copyright"),
)

#: Windows XP* tags live in IFD0 and are UTF-16LE encoded.
_XP_TAGS: dict[int, str] = {
    0x9C9B: "exif.xp_title",
    0x9C9C: "exif.xp_comment",
    0x9C9D: "exif.xp_author",
    0x9C9E: "exif.xp_keywords",
    0x9C9F: "exif.xp_subject",
}

#: (EXIF tag, field key) pairs read from the Exif sub-IFD.
_EXIF_IFD_TAGS: tuple[tuple[int, str], ...] = (
    (0x9003, "exif.datetime_original"),
    (0x9004, "exif.datetime_digitized"),
    (0x927C, "exif.maker_note"),
    (0x9286, "exif.user_comment"),
    (0xA420, "exif.image_unique_id"),
    (0xA430, "exif.camera_owner_name"),
    (0xA431, "exif.body_serial_number"),
    (0xA433, "exif.lens_make"),
    (0xA434, "exif.lens_model"),
    (0xA435, "exif.lens_serial_number"),
)

_HANDLED_BASE_TAGS: frozenset[int] = frozenset(tag for tag, _ in _BASE_TAGS) | frozenset(_XP_TAGS)
_HANDLED_EXIF_TAGS: frozenset[int] = frozenset(tag for tag, _ in _EXIF_IFD_TAGS)

#: IFD0 tags that carry no personal information and are intentionally not
#: listed individually. They are still removed when a file is cleaned.
_TECHNICAL_BASE_TAGS: frozenset[int] = frozenset(
    {
        0x00FE,  # NewSubfileType
        0x0100,  # ImageWidth
        0x0101,  # ImageLength
        0x0102,  # BitsPerSample
        0x0103,  # Compression
        0x0106,  # PhotometricInterpretation
        0x0111,  # StripOffsets
        0x0112,  # Orientation
        0x0115,  # SamplesPerPixel
        0x0116,  # RowsPerStrip
        0x0117,  # StripByteCounts
        0x011A,  # XResolution
        0x011B,  # YResolution
        0x011C,  # PlanarConfiguration
        0x0128,  # ResolutionUnit
        0x013D,  # Predictor
        0x013E,  # WhitePoint
        0x013F,  # PrimaryChromaticities
        0x0201,  # JPEGInterchangeFormat
        0x0202,  # JPEGInterchangeFormatLength
        0x0211,  # YCbCrCoefficients
        0x0212,  # YCbCrSubSampling
        0x0213,  # YCbCrPositioning
        0x0214,  # ReferenceBlackWhite
        0x8769,  # ExifOffset
        0x8825,  # GPSInfo
    }
)

_TECHNICAL_EXIF_TAGS: frozenset[int] = frozenset(
    {
        0x829A,  # ExposureTime
        0x829D,  # FNumber
        0x8822,  # ExposureProgram
        0x8827,  # ISOSpeedRatings
        0x8830,  # SensitivityType
        0x8831,  # StandardOutputSensitivity
        0x8832,  # RecommendedExposureIndex
        0x8833,  # ISOSpeed
        0x8834,  # ISOSpeedLatitudeyyy
        0x8835,  # ISOSpeedLatitudezzz
        0x9000,  # ExifVersion
        0x9010,  # OffsetTime
        0x9011,  # OffsetTimeOriginal
        0x9012,  # OffsetTimeDigitized
        0x9101,  # ComponentsConfiguration
        0x9102,  # CompressedBitsPerPixel
        0x9201,  # ShutterSpeedValue
        0x9202,  # ApertureValue
        0x9203,  # BrightnessValue
        0x9204,  # ExposureBiasValue
        0x9205,  # MaxApertureValue
        0x9206,  # SubjectDistance
        0x9207,  # MeteringMode
        0x9208,  # LightSource
        0x9209,  # Flash
        0x920A,  # FocalLength
        0x9214,  # SubjectArea
        0x9290,  # SubSecTime
        0x9291,  # SubSecTimeOriginal
        0x9292,  # SubSecTimeDigitized
        0xA000,  # FlashpixVersion
        0xA001,  # ColorSpace
        0xA002,  # PixelXDimension
        0xA003,  # PixelYDimension
        0xA004,  # RelatedSoundFile
        0xA20B,  # FlashEnergy
        0xA20C,  # SpatialFrequencyResponse
        0xA20E,  # FocalPlaneXResolution
        0xA20F,  # FocalPlaneYResolution
        0xA210,  # FocalPlaneResolutionUnit
        0xA214,  # SubjectLocation
        0xA215,  # ExposureIndex
        0xA217,  # SensingMethod
        0xA300,  # FileSource
        0xA301,  # SceneType
        0xA302,  # CFAPattern
        0xA401,  # CustomRendered
        0xA402,  # ExposureMode
        0xA403,  # WhiteBalance
        0xA404,  # DigitalZoomRatio
        0xA405,  # FocalLengthIn35mmFilm
        0xA432,  # LensSpecification
        0xA406,  # SceneCaptureType
        0xA407,  # GainControl
        0xA408,  # Contrast
        0xA409,  # Saturation
        0xA40A,  # Sharpness
        0xA40B,  # DeviceSettingDescription
        0xA40C,  # SubjectDistanceRange
        0xA460,  # CompositeImage
        0xA461,  # SourceImageNumberOfCompositeImage
        0xA462,  # SourceExposureTimesOfCompositeImage
        0xEA1C,  # Padding
        0xEA1D,  # OffsetSchema
    }
)

#: GPS tags that are consumed by :func:`_extract_gps`.
_HANDLED_GPS_TAGS: frozenset[int] = frozenset({1, 2, 3, 4, 5, 6, 7, 27, 29})
#: GPS tags that are ignored (version marker only).
_IGNORED_GPS_TAGS: frozenset[int] = frozenset({0})

_MAX_VALUE_LENGTH = 400
_MAX_OTHER_TAGS = 24


def _clip(text: str) -> str:
    if len(text) <= _MAX_VALUE_LENGTH:
        return text
    return text[: _MAX_VALUE_LENGTH - 1] + "…"


def _item(key: str, value: str, source: str = "exif") -> MetadataItem:
    return MetadataItem(key=key, value=_clip(value), risk=risk_for_field(key), source=source)


def _safe_dict(mapping: Any) -> dict[int, Any]:
    try:
        return {int(key): value for key, value in dict(mapping).items()}
    except Exception:  # pragma: no cover - defensive around broken EXIF structures
        return {}


def _decode_bytes(data: bytes) -> str:
    data = data.split(b"\x00", 1)[0]
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1", errors="replace")


def _decode_text(value: Any) -> str:
    if isinstance(value, bytes):
        return _decode_bytes(value)
    return str(value)


def _format_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return _decode_bytes(value).strip()
    if isinstance(value, str):
        return value.replace("\x00", "").strip()
    if isinstance(value, (tuple, list)):
        parts = [_format_value(part) for part in value]
        return ", ".join(part for part in parts if part).strip()
    try:
        return str(value).replace("\x00", "").strip()
    except Exception:  # pragma: no cover - defensive
        return ""


def _decode_utf16(value: Any) -> str:
    if isinstance(value, bytes):
        data = value.rstrip(b"\x00")
        if not data:
            return ""
        if len(data) % 2:
            data += b"\x00"
        return data.decode("utf-16-le", errors="replace").replace("\x00", "").strip()
    return str(value).replace("\x00", "").strip()


def decode_user_comment(value: Any) -> str:
    """Decode an EXIF UserComment (or GPSProcessingMethod) value."""
    if not isinstance(value, bytes):
        return _format_value(value)
    value = value.rstrip(b"\x00")
    if not value:
        return ""
    prefix = b""
    if len(value) >= 8:
        prefix = value[:8]
    if prefix == b"ASCII\x00\x00\x00":
        return _decode_bytes(value[8:])
    if prefix == b"UNICODE\x00":
        data = value[8:]
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            return data.decode("utf-16", errors="replace").replace("\x00", "").strip()
        return data.decode("utf-16-le", errors="replace").replace("\x00", "").strip()
    if prefix == b"JIS\x00\x00\x00\x00\x00":
        try:
            return value[8:].decode("shift_jis", errors="replace").strip()
        except LookupError:  # pragma: no cover - codec always available
            return value[8:].decode("latin-1", errors="replace").strip()
    if prefix == b"\x00" * 8:
        return ""
    return _decode_bytes(value).strip()


def _to_float(value: Any) -> float | None:
    try:
        if isinstance(value, (tuple, list)):
            raise TypeError("sequence")
        return float(value)
    except (TypeError, ValueError, ZeroDivisionError, OverflowError):
        return None


def _dms_to_float(value: Any) -> float | None:
    try:
        if isinstance(value, (tuple, list)):
            parts = [float(part) for part in value[:3]]
            if not parts:
                return None
            degrees = parts[0]
            if len(parts) > 1:
                degrees += parts[1] / 60.0
            if len(parts) > 2:
                degrees += parts[2] / 3600.0
            return degrees
        return float(value)
    except (TypeError, ValueError, ZeroDivisionError, OverflowError):
        return None


def _gps_coordinate(value: Any, ref: Any) -> float | None:
    degrees = _dms_to_float(value)
    if degrees is None:
        return None
    text = _decode_text(ref).strip().upper()
    if text == "S" or text == "W":
        degrees = -degrees
    return degrees


def _altitude_is_below(ref: Any) -> bool:
    if isinstance(ref, bytes):
        return bool(ref) and ref[0] == 1
    if isinstance(ref, bool):
        return False
    if isinstance(ref, int):
        return ref == 1
    return str(ref).strip() == "1"


def _extract_gps(gps: dict[int, Any]) -> list[MetadataItem]:
    items: list[MetadataItem] = []
    latitude = _gps_coordinate(gps.get(2), gps.get(1))
    longitude = _gps_coordinate(gps.get(4), gps.get(3))
    if latitude is not None and longitude is not None:
        items.append(_item("exif.gps", f"{latitude:.6f}, {longitude:.6f}", "exif_gps"))

    altitude = _to_float(gps.get(6)) if gps.get(6) is not None else None
    if altitude is not None:
        if _altitude_is_below(gps.get(5)):
            altitude = -altitude
        items.append(_item("exif.gps_altitude", f"{altitude:g}", "exif_gps"))

    date_text = ""
    if gps.get(29) is not None:
        date_text = _format_value(gps.get(29))
    time_text = ""
    time_value = gps.get(7)
    if isinstance(time_value, (tuple, list)) and len(time_value) >= 3:
        parts = [_to_float(part) for part in time_value[:3]]
        if all(part is not None for part in parts):
            hour, minute, second = (float(part) for part in parts)  # type: ignore[arg-type]
            time_text = f"{int(hour):02d}:{int(minute):02d}:{int(second):02d}"
    elif time_value is not None:
        time_text = _format_value(time_value)
    combined = " ".join(part for part in (date_text, time_text) if part)
    if combined:
        items.append(_item("exif.gps_datetime", f"{combined} UTC", "exif_gps"))

    if gps.get(27) is not None:
        method = decode_user_comment(gps.get(27))
        if method:
            items.append(_item("exif.gps_processing_method", method, "exif_gps"))
    return items


def _tag_name(tag: int) -> str:
    return str(ExifTags.TAGS.get(tag, f"0x{tag:04X}"))


def extract_exif_items(exif: Any) -> list[MetadataItem]:
    """Return the curated metadata fields found in a Pillow ``Exif`` object."""
    base = _safe_dict(exif)
    exif_ifd = _safe_dict(exif.get_ifd(_EXIF_IFD))
    gps_ifd = _safe_dict(exif.get_ifd(_GPS_IFD))

    items: list[MetadataItem] = []

    for tag, key in _BASE_TAGS:
        if tag not in base:
            continue
        text = _format_value(base[tag])
        if text:
            items.append(_item(key, text))
    for tag, key in _XP_TAGS.items():
        if tag not in base:
            continue
        text = _decode_utf16(base[tag])
        if text:
            items.append(_item(key, text))

    for tag, key in _EXIF_IFD_TAGS:
        if tag not in exif_ifd:
            continue
        raw = exif_ifd[tag]
        if key == "exif.maker_note":
            size = len(raw) if isinstance(raw, (bytes, bytearray)) else len(str(raw))
            text = str(size)
        elif key == "exif.user_comment":
            text = decode_user_comment(raw)
        else:
            text = _format_value(raw)
        if text:
            items.append(_item(key, text))

    items.extend(_extract_gps(gps_ifd))

    other_names: list[str] = []
    for tag in base:
        if tag in _HANDLED_BASE_TAGS or tag in _TECHNICAL_BASE_TAGS:
            continue
        other_names.append(_tag_name(tag))
    for tag in exif_ifd:
        if tag in _HANDLED_EXIF_TAGS or tag in _TECHNICAL_EXIF_TAGS:
            continue
        other_names.append(_tag_name(tag))
    for tag in gps_ifd:
        if tag in _HANDLED_GPS_TAGS or tag in _IGNORED_GPS_TAGS:
            continue
        other_names.append(_tag_name(tag))
    if other_names:
        unique = sorted(set(other_names))
        if len(unique) > _MAX_OTHER_TAGS:
            shown = unique[:_MAX_OTHER_TAGS]
            text = ", ".join(shown) + f" (+{len(unique) - _MAX_OTHER_TAGS})"
        else:
            text = ", ".join(unique)
        items.append(_item("exif.other", text))

    return items
