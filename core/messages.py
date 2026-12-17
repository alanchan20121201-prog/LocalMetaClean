"""Small localization helpers shared by the CLI and the GUI."""

from __future__ import annotations

from .errors import MetaCleanError
from .i18n import Translator
from .models import MetadataItem, RiskLevel, RiskSummary


def risk_label(translator: Translator, risk: RiskLevel) -> str:
    return translator.t(f"risk.{risk.value}")


def field_label(translator: Translator, key: str) -> str:
    return translator.t(f"fields.{key}")


def item_label(translator: Translator, item: MetadataItem | str) -> str:
    key = item.key if isinstance(item, MetadataItem) else item
    return field_label(translator, key)


def warning_label(translator: Translator, code: str) -> str:
    return translator.t(f"warnings.{code}")


def format_risk_summary(translator: Translator, summary: RiskSummary) -> str:
    highest = summary.highest
    if highest is None or summary.total == 0:
        return translator.t("risk.summary_none")
    return translator.t(
        "risk.summary",
        highest=translator.t(f"risk.{highest.value}"),
        high=summary.high,
        medium=summary.medium,
        low=summary.low,
    )


def localized_error(translator: Translator, error: BaseException) -> str:
    if isinstance(error, MetaCleanError):
        code = error.code
        detail = error.detail
    else:
        code = "processing_failed"
        detail = f"{type(error).__name__}: {error}"
    key = f"errors.{code}"
    message = translator.t(key)
    if message == key:
        message = translator.t("errors.processing_failed")
    if detail:
        return translator.t("errors.with_detail", message=message, detail=detail)
    return message
