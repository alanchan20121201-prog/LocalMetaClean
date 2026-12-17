"""Plain data models shared by the core engine, the CLI and the GUI."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any


class RiskLevel(StrEnum):
    """How much privacy risk a metadata field represents."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

    @property
    def rank(self) -> int:
        """Sort key: HIGH first, then MEDIUM, then LOW."""
        return _RISK_ORDER[self.value]


_RISK_ORDER = {"high": 0, "medium": 1, "low": 2}


@dataclass(frozen=True)
class MetadataItem:
    """One metadata field found in a file.

    ``key`` is a stable identifier (for example ``exif.gps``). Its display
    label is looked up in the locale files under ``fields.<key>``.
    ``source`` names where the value came from (``exif``, ``png_text``,
    ``pdf_info``, ...) and is a technical identifier, not user-facing copy.
    """

    key: str
    value: str
    risk: RiskLevel
    source: str = ""

    def to_dict(self) -> dict[str, str]:
        return {
            "key": self.key,
            "value": self.value,
            "risk": self.risk.value,
            "source": self.source,
        }


@dataclass(frozen=True)
class RiskSummary:
    high: int = 0
    medium: int = 0
    low: int = 0

    @property
    def total(self) -> int:
        return self.high + self.medium + self.low

    @property
    def highest(self) -> RiskLevel | None:
        if self.high:
            return RiskLevel.HIGH
        if self.medium:
            return RiskLevel.MEDIUM
        if self.low:
            return RiskLevel.LOW
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "highest": self.highest.value if self.highest else None,
            "high": self.high,
            "medium": self.medium,
            "low": self.low,
        }


def summarize_items(items: Iterable[MetadataItem]) -> RiskSummary:
    high = medium = low = 0
    for item in items:
        if item.risk is RiskLevel.HIGH:
            high += 1
        elif item.risk is RiskLevel.MEDIUM:
            medium += 1
        else:
            low += 1
    return RiskSummary(high=high, medium=medium, low=low)


def sort_items_by_risk(items: Iterable[MetadataItem]) -> list[MetadataItem]:
    """Return items ordered with the riskiest fields first (stable by key)."""
    return sorted(items, key=lambda item: (item.risk.rank, item.key))


@dataclass(frozen=True)
class Inspection:
    """Result of reading the metadata of one file without modifying it."""

    path: Path
    kind: str
    format: str
    items: tuple[MetadataItem, ...]

    @property
    def summary(self) -> RiskSummary:
        return summarize_items(self.items)

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": str(self.path),
            "kind": self.kind,
            "format": self.format,
            "risk": self.summary.to_dict(),
            "fields": [item.to_dict() for item in self.items],
        }


@dataclass(frozen=True)
class CleanResult:
    """Result of cleaning one file, including the before/after comparison."""

    source: Path
    output: Path
    before: Inspection
    after: Inspection
    removed: tuple[MetadataItem, ...]
    remaining: tuple[MetadataItem, ...]
    warnings: tuple[str, ...] = ()

    @property
    def removed_count(self) -> int:
        return len(self.removed)

    @property
    def remaining_count(self) -> int:
        return len(self.remaining)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": str(self.source),
            "output": str(self.output),
            "warnings": list(self.warnings),
            "removed_count": self.removed_count,
            "remaining_count": self.remaining_count,
            "removed": [item.to_dict() for item in self.removed],
            "remaining": [item.to_dict() for item in self.remaining],
            "before": self.before.to_dict(),
            "after": self.after.to_dict(),
        }
