"""Tests for locale loading, system language matching and fallback rules."""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from core.errors import UnknownLanguageError
from core.i18n import (
    SUPPORTED_LANGUAGES,
    Translator,
    load_translator,
    match_language,
    resolve_locale,
    system_language_tags,
)
from tests.conftest import LOCALES_DIR


def _read_locale(language: str) -> dict[str, Any]:
    return json.loads((LOCALES_DIR / f"{language}.json").read_text(encoding="utf-8"))


def _flatten(data: dict[str, Any], prefix: str = "") -> dict[str, str]:
    flat: dict[str, str] = {}
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            flat.update(_flatten(value, path))
        else:
            flat[path] = value
    return flat


def _copy_locales(tmp_path: Path) -> Path:
    target = tmp_path / "locales"
    shutil.copytree(LOCALES_DIR, target)
    return target


def _edit_locale(directory: Path, language: str, mutate: Callable[[dict[str, Any]], None]) -> None:
    path = directory / f"{language}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    mutate(data)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


# --------------------------------------------------------------- matching
@pytest.mark.parametrize(
    ("tag", "expected"),
    [
        ("ja-JP", "ja"),
        ("ja", "ja"),
        ("zh-TW", "zh-Hant"),
        ("zh-HK", "zh-Hant"),
        ("zh-MO", "zh-Hant"),
        ("zh-CN", "zh-Hans"),
        ("zh-SG", "zh-Hans"),
        ("zh-Hant", "zh-Hant"),
        ("zh-Hans", "zh-Hans"),
        ("zh-Hant-TW", "zh-Hant"),
        ("zh-Hans-CN", "zh-Hans"),
        ("zh", "zh-Hans"),
        ("en-GB", "en"),
        ("en", "en"),
        ("zh_TW.UTF-8", "zh-Hant"),
        ("ja_JP.UTF-8", "ja"),
    ],
)
def test_match_language_exact_and_primary(tag: str, expected: str) -> None:
    language, reason = match_language(tag)
    assert language == expected
    assert reason in ("exact", "primary")


@pytest.mark.parametrize("tag", ["fr-FR", "de-DE", "ko-KR", "es", "C", ""])
def test_match_language_unsupported(tag: str) -> None:
    language, _ = match_language(tag)
    assert language is None


# ------------------------------------------------------------- resolution
@pytest.mark.parametrize(
    ("tag", "expected_language", "expected_reason"),
    [
        ("ja-JP", "ja", "system_primary"),
        ("zh-TW", "zh-Hant", "system_primary"),
        ("zh-CN", "zh-Hans", "system_primary"),
        ("zh-Hant", "zh-Hant", "system_exact"),
        ("zh-Hans", "zh-Hans", "system_exact"),
        ("en-US", "en", "system_primary"),
    ],
)
def test_auto_resolution_from_system_tags(
    tag: str, expected_language: str, expected_reason: str
) -> None:
    selection = resolve_locale("auto", system_tags=[tag], locales_dir=LOCALES_DIR)
    assert selection.language == expected_language
    assert selection.reason == expected_reason
    assert selection.used_fallback is False


def test_unsupported_system_language_falls_back_to_english() -> None:
    selection = resolve_locale("auto", system_tags=["fr-FR", "de-DE"], locales_dir=LOCALES_DIR)
    assert selection.language == "en"
    assert selection.reason == "system_unsupported"
    assert selection.used_fallback is True


def test_auto_uses_first_supported_system_tag() -> None:
    selection = resolve_locale(
        "auto", system_tags=["fr-FR", "zh-TW", "ja-JP"], locales_dir=LOCALES_DIR
    )
    assert selection.language == "zh-Hant"
    assert selection.system_tag == "zh-TW"


def test_auto_without_any_system_tag_falls_back_to_english() -> None:
    selection = resolve_locale("auto", system_tags=[], locales_dir=LOCALES_DIR)
    assert selection.language == "en"
    assert selection.reason == "system_unsupported"


@pytest.mark.parametrize("language", SUPPORTED_LANGUAGES)
def test_explicit_supported_language_resolves(language: str) -> None:
    selection = resolve_locale(language, locales_dir=LOCALES_DIR)
    assert selection.language == language
    assert selection.reason == "requested"
    assert selection.missing_keys == ()


def test_unknown_explicit_language_raises() -> None:
    with pytest.raises(UnknownLanguageError):
        resolve_locale("fr", locales_dir=LOCALES_DIR)
    with pytest.raises(UnknownLanguageError):
        load_translator("fr", locales_dir=LOCALES_DIR)


# -------------------------------------------------------------- fallback
def test_incomplete_translation_falls_back_to_english_as_a_whole(tmp_path: Path) -> None:
    directory = _copy_locales(tmp_path)
    _edit_locale(directory, "ja", lambda data: data["risk"].pop("high"))

    selection = resolve_locale("auto", system_tags=["ja-JP"], locales_dir=directory)
    assert selection.language == "en"
    assert selection.reason == "incomplete"
    assert "risk.high" in selection.missing_keys

    translator = load_translator("ja", locales_dir=directory)
    assert translator.language == "en"
    # Nothing from the partial Japanese catalog may leak into the interface.
    english = _read_locale("en")
    assert translator.t("risk.high") == english["risk"]["high"]
    assert translator.t("app.tagline") == english["app"]["tagline"]
    assert translator.t("fields.pdf.author") == english["fields"]["pdf.author"]


def test_missing_locale_file_falls_back_to_english(tmp_path: Path) -> None:
    directory = _copy_locales(tmp_path)
    (directory / "zh-Hant.json").unlink()

    selection = resolve_locale("auto", system_tags=["zh-TW"], locales_dir=directory)
    assert selection.language == "en"
    assert selection.reason == "incomplete"
    assert "app.tagline" in selection.missing_keys

    translator = load_translator("zh-Hant", locales_dir=directory)
    assert translator.language == "en"
    assert translator.t("risk.high") == _read_locale("en")["risk"]["high"]


def test_empty_translation_counts_as_missing(tmp_path: Path) -> None:
    directory = _copy_locales(tmp_path)
    _edit_locale(directory, "zh-Hans", lambda data: data["risk"].__setitem__("low", ""))

    selection = resolve_locale("zh-Hans", locales_dir=directory)
    assert selection.language == "en"
    assert selection.reason == "incomplete"
    assert "risk.low" in selection.missing_keys


def test_placeholder_mismatch_falls_back_to_english(tmp_path: Path) -> None:
    directory = _copy_locales(tmp_path)
    _edit_locale(
        directory,
        "ja",
        lambda data: data["risk"].__setitem__("summary", "リスク：{highest} — 高 {high} 件"),
    )

    selection = resolve_locale("auto", system_tags=["ja-JP"], locales_dir=directory)
    assert selection.language == "en"
    assert selection.reason == "incomplete"
    assert "risk.summary" in selection.missing_keys


def test_malformed_locale_json_falls_back_to_english(tmp_path: Path) -> None:
    directory = _copy_locales(tmp_path)
    (directory / "ja.json").write_text("{not valid json", encoding="utf-8")

    selection = resolve_locale("ja", locales_dir=directory)
    assert selection.language == "en"
    assert selection.reason == "incomplete"


# ------------------------------------------------------------ catalogues
def test_all_shipped_locales_contain_exactly_the_english_keys() -> None:
    english_keys = set(_flatten(_read_locale("en")))
    for language in SUPPORTED_LANGUAGES:
        flat = _flatten(_read_locale(language))
        assert set(flat) == english_keys, f"key mismatch in {language}.json"
        empty = [key for key, value in flat.items() if not value.strip()]
        assert empty == [], f"empty values in {language}.json: {empty}"


def test_native_names_come_from_locale_files() -> None:
    translator = load_translator("en")
    for language in SUPPORTED_LANGUAGES:
        expected = _read_locale(language)["_meta"]["native_name"]
        assert translator.native_names[language] == expected


def test_explicit_translator_uses_translated_values() -> None:
    for language in SUPPORTED_LANGUAGES:
        translator = load_translator(language)
        data = _read_locale(language)
        assert translator.language == language
        assert translator.t("risk.high") == data["risk"]["high"]
        assert translator.t("fields.exif.gps") == data["fields"]["exif.gps"]


def test_translator_formats_placeholders() -> None:
    translator = load_translator("en")
    assert translator.t("cli.removed_count", count=3) == "Removed fields: 3"
    assert translator.t("cli.clean_done", count=2, failed=1) == (
        "Cleaned 2 file(s); 1 failed."
    )


def test_translator_missing_key_falls_back_to_english_then_key() -> None:
    english = _flatten(_read_locale("en"))
    selection = resolve_locale("en", locales_dir=LOCALES_DIR)
    partial = Translator(selection, catalog={"risk.high": "Hoch"}, english=english)
    assert partial.t("risk.high") == "Hoch"
    assert partial.t("risk.low") == english["risk.low"]
    assert partial.t("no.such.key") == "no.such.key"


def test_translator_tolerates_missing_placeholder_argument() -> None:
    translator = load_translator("en")
    assert translator.t("cli.removed_count") == "Removed fields: {count}"


# --------------------------------------------------- system tag detection
def test_system_language_tags_reads_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LANG", "zh_TW.UTF-8")
    tags = system_language_tags()
    assert tags[0] == "zh-TW"


def test_system_language_tags_prefers_language_list(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LANGUAGE", "ja_JP:zh_CN")
    tags = system_language_tags()
    assert tags[:2] == ["ja-JP", "zh-CN"]


def test_auto_resolution_uses_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LANG", "ja_JP.UTF-8")
    selection = resolve_locale("auto", locales_dir=LOCALES_DIR)
    assert selection.language == "ja"
