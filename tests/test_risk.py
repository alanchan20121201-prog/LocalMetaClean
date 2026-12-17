"""Tests for metadata risk classification and summaries."""

from __future__ import annotations

import pytest

from core.i18n import SUPPORTED_LANGUAGES, load_translator
from core.models import (
    MetadataItem,
    RiskLevel,
    RiskSummary,
    sort_items_by_risk,
    summarize_items,
)
from core.risk import FIELD_RISK, classify_field, risk_for_field


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("exif.gps", RiskLevel.HIGH),
        ("exif.gps_altitude", RiskLevel.HIGH),
        ("exif.artist", RiskLevel.HIGH),
        ("exif.camera_owner_name", RiskLevel.HIGH),
        ("exif.body_serial_number", RiskLevel.HIGH),
        ("exif.software", RiskLevel.LOW),
        ("image.icc_profile", RiskLevel.LOW),
        ("exif.model", RiskLevel.MEDIUM),
        ("pdf.author", RiskLevel.HIGH),
        ("pdf.custom", RiskLevel.HIGH),
        ("pdf.xmp", RiskLevel.HIGH),
        ("pdf.revision_history", RiskLevel.HIGH),
        ("pdf.producer", RiskLevel.LOW),
        ("pdf.title", RiskLevel.MEDIUM),
    ],
)
def test_known_fields_have_expected_risk(key: str, expected: RiskLevel) -> None:
    assert risk_for_field(key) is expected
    assert classify_field(key) is expected


def test_unknown_field_defaults_to_medium() -> None:
    assert risk_for_field("exif.not_a_real_field") is RiskLevel.MEDIUM


def test_risk_summary_counts_and_highest() -> None:
    items = [
        MetadataItem("exif.artist", "Alice", RiskLevel.HIGH),
        MetadataItem("exif.make", "Canon", RiskLevel.MEDIUM),
        MetadataItem("exif.software", "App", RiskLevel.LOW),
        MetadataItem("exif.model", "EOS", RiskLevel.MEDIUM),
    ]
    summary = summarize_items(items)
    assert summary == RiskSummary(high=1, medium=2, low=1)
    assert summary.total == 4
    assert summary.highest is RiskLevel.HIGH


def test_empty_summary_has_no_highest() -> None:
    summary = summarize_items([])
    assert summary.total == 0
    assert summary.highest is None


def test_sort_items_by_risk_orders_high_first() -> None:
    low = MetadataItem("exif.software", "App", RiskLevel.LOW)
    high_b = MetadataItem("exif.model", "EOS", RiskLevel.HIGH)
    high_a = MetadataItem("exif.artist", "Alice", RiskLevel.HIGH)
    medium = MetadataItem("exif.make", "Canon", RiskLevel.MEDIUM)
    ordered = sort_items_by_risk([low, high_b, medium, high_a])
    assert [item.key for item in ordered] == [
        "exif.artist",
        "exif.model",
        "exif.make",
        "exif.software",
    ]


def test_every_risk_field_has_a_label_in_every_language() -> None:
    for language in SUPPORTED_LANGUAGES:
        translator = load_translator(language)
        for key in FIELD_RISK:
            tag = f"fields.{key}"
            assert translator.has(tag), f"{tag} missing in {language}"
            assert translator.t(tag) != tag
