"""Risk classification rules for metadata fields.

The classification is intentionally conservative: anything that can identify
a person, an organisation, a device or a document's edit history is high or
medium risk. Unknown field keys default to medium risk.
"""

from __future__ import annotations

from .models import MetadataItem, RiskLevel, summarize_items

_HIGH = RiskLevel.HIGH
_MEDIUM = RiskLevel.MEDIUM
_LOW = RiskLevel.LOW

#: Risk of each image metadata field key.
IMAGE_FIELD_RISK: dict[str, RiskLevel] = {
    "exif.description": _MEDIUM,
    "exif.make": _MEDIUM,
    "exif.model": _MEDIUM,
    "exif.software": _LOW,
    "exif.datetime": _MEDIUM,
    "exif.artist": _HIGH,
    "exif.copyright": _MEDIUM,
    "exif.datetime_original": _MEDIUM,
    "exif.datetime_digitized": _MEDIUM,
    "exif.user_comment": _MEDIUM,
    "exif.image_unique_id": _HIGH,
    "exif.camera_owner_name": _HIGH,
    "exif.body_serial_number": _HIGH,
    "exif.lens_serial_number": _HIGH,
    "exif.lens_make": _MEDIUM,
    "exif.lens_model": _MEDIUM,
    "exif.maker_note": _MEDIUM,
    "exif.xp_title": _MEDIUM,
    "exif.xp_comment": _MEDIUM,
    "exif.xp_author": _HIGH,
    "exif.xp_keywords": _MEDIUM,
    "exif.xp_subject": _MEDIUM,
    "exif.host_computer": _MEDIUM,
    "exif.gps": _HIGH,
    "exif.gps_altitude": _HIGH,
    "exif.gps_datetime": _MEDIUM,
    "exif.gps_processing_method": _LOW,
    "exif.other": _MEDIUM,
    "image.xmp": _HIGH,
    "image.icc_profile": _LOW,
    "jpeg.comment": _MEDIUM,
    "png.author": _HIGH,
    "png.copyright": _MEDIUM,
    "png.software": _LOW,
    "png.text_other": _MEDIUM,
}

#: Risk of each PDF metadata field key.
PDF_FIELD_RISK: dict[str, RiskLevel] = {
    "pdf.title": _MEDIUM,
    "pdf.author": _HIGH,
    "pdf.subject": _MEDIUM,
    "pdf.keywords": _MEDIUM,
    "pdf.creator": _LOW,
    "pdf.producer": _LOW,
    "pdf.creation_date": _MEDIUM,
    "pdf.mod_date": _MEDIUM,
    "pdf.trapped": _LOW,
    "pdf.custom": _HIGH,
    "pdf.xmp": _HIGH,
    "pdf.page_xmp": _HIGH,
    "pdf.revision_history": _HIGH,
    "pdf.piece_info": _HIGH,
}

FIELD_RISK: dict[str, RiskLevel] = {**IMAGE_FIELD_RISK, **PDF_FIELD_RISK}


def risk_for_field(key: str) -> RiskLevel:
    """Return the risk level for a metadata field key (default: medium)."""
    return FIELD_RISK.get(key, _MEDIUM)


#: Public alias kept for callers that prefer the "classify" wording.
classify_field = risk_for_field


def summarize_risk(items: list[MetadataItem]) -> dict[str, int]:
    """Small JSON-friendly risk count mapping (used by reports and tests)."""
    summary = summarize_items(items)
    return {"high": summary.high, "medium": summary.medium, "low": summary.low}
