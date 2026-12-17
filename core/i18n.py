"""Locale loading, system-language detection and fallback rules.

Everything here is local: locale JSON files shipped with the application,
environment variables, the OS locale and (on Windows) the UI-language LCID.
No network access is involved at any point.

Fallback rules
--------------
1. An explicit language (``--lang ja``) is used when its catalog is complete.
2. ``auto`` tries the system language tags in order: exact match first
   (``zh-Hant``), then primary-language/region matching (``zh-TW`` ->
   ``zh-Hant``, ``zh-CN`` -> ``zh-Hans``, ``ja-JP`` -> ``ja``).
3. If no system tag matches, English is used.
4. If the chosen catalog is missing any key from the English catalog, or a
   placeholder differs, the *whole* language falls back to English so a
   half-translated interface is never shown.
"""

from __future__ import annotations

import json
import locale
import os
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from string import Formatter
from typing import Any

from .errors import LocaleDataError, UnknownLanguageError

SUPPORTED_LANGUAGES: tuple[str, ...] = ("en", "zh-Hant", "zh-Hans", "ja")
DEFAULT_LANGUAGE = "en"
AUTO = "auto"
LANGUAGE_CHOICES: tuple[str, ...] = (AUTO, *SUPPORTED_LANGUAGES)

#: Chinese region/script subtags mapped to the supported Chinese locales.
_CHINESE_SUBTAGS: dict[str, str] = {
    "hant": "zh-Hant",
    "tw": "zh-Hant",
    "hk": "zh-Hant",
    "mo": "zh-Hant",
    "hans": "zh-Hans",
    "cn": "zh-Hans",
    "sg": "zh-Hans",
}

#: Bare "zh" with no region or script subtag resolves to Simplified Chinese.
#: This is a documented convention (see README, "Languages").
_DEFAULT_CHINESE = "zh-Hans"

_META_PREFIX = "_meta."


@dataclass(frozen=True)
class LocaleSelection:
    """Outcome of resolving the requested language to a concrete catalog."""

    requested: str
    language: str
    reason: str
    system_tag: str | None = None
    missing_keys: tuple[str, ...] = ()

    @property
    def used_fallback(self) -> bool:
        """True when the requested/system language could not be used as-is."""
        return self.reason in ("incomplete", "system_unsupported")


class _InvalidLocale(Exception):
    pass


def _flatten(data: Mapping[str, Any], prefix: str = "") -> dict[str, str]:
    flat: dict[str, str] = {}
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(value, dict):
            flat.update(_flatten(value, path))
        elif isinstance(value, str):
            flat[path] = value
        else:
            raise _InvalidLocale(f"non-string value at {path}")
    return flat


def _load_catalog(directory: Path, language: str) -> dict[str, str] | None:
    """Load one locale file, or return None if it is missing or malformed."""
    path = directory / f"{language}.json"
    try:
        with path.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)
    except (OSError, ValueError):
        return None
    if not isinstance(raw, dict):
        return None
    try:
        return _flatten(raw)
    except _InvalidLocale:
        return None


def _required_keys(english: Mapping[str, str]) -> tuple[str, ...]:
    return tuple(sorted(key for key in english if not key.startswith(_META_PREFIX)))


def _placeholders(template: str) -> frozenset[str] | None:
    names: set[str] = set()
    try:
        for _, field_name, _, _ in Formatter().parse(template):
            if field_name is None:
                continue
            name = field_name.split(".", 1)[0].split("[", 1)[0]
            if name:
                names.add(name)
    except ValueError:
        return None
    return frozenset(names)


def _catalog_problems(catalog: Mapping[str, str], english: Mapping[str, str]) -> tuple[str, ...]:
    """Return keys that are missing, empty or have mismatched placeholders."""
    problems: list[str] = []
    for key in _required_keys(english):
        template = catalog.get(key)
        if template is None or template == "":
            problems.append(key)
            continue
        expected = _placeholders(english[key])
        actual = _placeholders(template)
        if actual is None or expected != actual:
            problems.append(key)
    return tuple(problems)


def _resolve_locales_dir(locales_dir: str | os.PathLike[str] | None = None) -> Path:
    candidates: list[Path] = []
    if locales_dir is not None:
        candidates.append(Path(locales_dir))
    else:
        if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
            candidates.append(Path(sys._MEIPASS) / "locales")  # type: ignore[attr-defined]
        candidates.append(Path(__file__).resolve().parent.parent / "locales")
        candidates.append(Path(sys.prefix) / "locales")
        if sys.executable:
            candidates.append(Path(sys.executable).resolve().parent / "locales")
    for candidate in candidates:
        if (candidate / "en.json").is_file():
            return candidate
    raise LocaleDataError(detail=f"locales directory not found (en.json missing) in {candidates}")


def _load_all(
    directory: Path,
) -> tuple[dict[str, str], dict[str, dict[str, str]], dict[str, str]]:
    english = _load_catalog(directory, "en")
    if english is None or "app.name" not in english:
        raise LocaleDataError(detail=f"missing or invalid en.json in {directory}")
    catalogs: dict[str, dict[str, str]] = {"en": english}
    for language in SUPPORTED_LANGUAGES:
        if language == DEFAULT_LANGUAGE:
            continue
        catalog = _load_catalog(directory, language)
        if catalog is not None:
            catalogs[language] = catalog
    native_names: dict[str, str] = {}
    for language in SUPPORTED_LANGUAGES:
        catalog = catalogs.get(language) or {}
        native_names[language] = catalog.get("_meta.native_name") or language
    return english, catalogs, native_names


def _normalize_tag(tag: str) -> str:
    text = tag.strip()
    if not text:
        return ""
    text = text.split("@", 1)[0].split(".", 1)[0]
    parts = [part for part in text.replace("_", "-").split("-") if part]
    if not parts:
        return ""
    normalized = [parts[0].lower()]
    for part in parts[1:]:
        if len(part) == 4 and part.isalpha():
            normalized.append(part.title())
        elif len(part) == 2 and part.isalpha():
            normalized.append(part.upper())
        else:
            normalized.append(part.lower())
    return "-".join(normalized)


def match_language(tag: str) -> tuple[str | None, str]:
    """Match one system locale tag to a supported language.

    Returns ``(language, reason)`` where reason is ``exact``, ``primary`` or
    ``unsupported``. ``language`` is None when nothing matches.
    """
    normalized = _normalize_tag(tag)
    if not normalized:
        return None, "unsupported"
    for language in SUPPORTED_LANGUAGES:
        if language.lower() == normalized.lower():
            return language, "exact"
    parts = normalized.split("-")
    primary = parts[0].lower()
    if primary in ("en", "ja"):
        return primary, "primary"
    if primary == "zh":
        for subtag in parts[1:]:
            mapped = _CHINESE_SUBTAGS.get(subtag.lower())
            if mapped is not None:
                return mapped, "primary"
        return _DEFAULT_CHINESE, "primary"
    return None, "unsupported"


def _windows_ui_language_tag() -> str | None:
    if os.name != "nt":
        return None
    try:
        import ctypes

        language_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()  # type: ignore[attr-defined]
        mapping = getattr(locale, "windows_locale", {})
        name = mapping.get(language_id)
        if name:
            return str(name)
    except Exception:
        return None
    return None


def system_language_tags() -> list[str]:
    """Return local system language tags, most preferred first (no network)."""
    tags: list[str] = []
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        raw = os.environ.get(name, "").strip()
        if not raw:
            continue
        if name == "LANGUAGE":
            tags.extend(part for part in raw.split(":") if part)
        else:
            tags.append(raw)
    windows_tag = _windows_ui_language_tag()
    if windows_tag:
        tags.append(windows_tag)
    try:
        locale_name = locale.getlocale()[0]
        if locale_name:
            tags.append(locale_name)
    except (ValueError, TypeError):
        pass
    normalized: list[str] = []
    seen: set[str] = set()
    for tag in tags:
        value = _normalize_tag(tag)
        if value and value not in seen:
            seen.add(value)
            normalized.append(value)
    return normalized


def resolve_locale(
    requested: str = AUTO,
    *,
    system_tags: Iterable[str] | None = None,
    locales_dir: str | os.PathLike[str] | None = None,
) -> LocaleSelection:
    """Resolve a requested language (``auto`` or a supported code)."""
    if requested != AUTO and requested not in SUPPORTED_LANGUAGES:
        raise UnknownLanguageError(str(requested))

    directory = _resolve_locales_dir(locales_dir)
    english, catalogs, _ = _load_all(directory)

    def problems_for(language: str) -> tuple[str, ...]:
        if language == DEFAULT_LANGUAGE:
            return ()
        catalog = catalogs.get(language)
        if catalog is None:
            return _required_keys(english)
        return _catalog_problems(catalog, english)

    if requested != AUTO:
        missing = problems_for(requested)
        if missing:
            return LocaleSelection(
                requested=requested,
                language=DEFAULT_LANGUAGE,
                reason="incomplete",
                missing_keys=missing,
            )
        return LocaleSelection(requested=requested, language=requested, reason="requested")

    tags = list(system_tags) if system_tags is not None else system_language_tags()
    for tag in tags:
        language, match_reason = match_language(tag)
        if language is None:
            continue
        missing = problems_for(language)
        if missing:
            return LocaleSelection(
                requested=AUTO,
                language=DEFAULT_LANGUAGE,
                reason="incomplete",
                system_tag=tag,
                missing_keys=missing,
            )
        return LocaleSelection(
            requested=AUTO,
            language=language,
            reason=f"system_{match_reason}",
            system_tag=tag,
        )
    return LocaleSelection(requested=AUTO, language=DEFAULT_LANGUAGE, reason="system_unsupported")


class Translator:
    """Looks up localized strings and formats placeholders.

    Missing keys fall back to English, and then to the key itself, so a bug in
    a catalog can never crash the interface.
    """

    def __init__(
        self,
        selection: LocaleSelection,
        catalog: Mapping[str, str],
        english: Mapping[str, str],
        native_names: Mapping[str, str] | None = None,
    ) -> None:
        self.selection = selection
        self.language = selection.language
        self._catalog = catalog
        self._english = english
        self.native_names = dict(native_names or {})

    @property
    def requested(self) -> str:
        return self.selection.requested

    def has(self, key: str) -> bool:
        return key in self._catalog

    def native_name(self, language: str) -> str:
        return self.native_names.get(language, language)

    def t(self, key: str, **kwargs: object) -> str:
        template = self._catalog.get(key)
        if template is None:
            template = self._english.get(key)
        if template is None:
            return key
        if not kwargs:
            return template
        try:
            return template.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            return template


def load_translator(
    requested: str = AUTO,
    *,
    system_tags: Iterable[str] | None = None,
    locales_dir: str | os.PathLike[str] | None = None,
) -> Translator:
    """Resolve a language and return a ready-to-use :class:`Translator`."""
    selection = resolve_locale(requested, system_tags=system_tags, locales_dir=locales_dir)
    directory = _resolve_locales_dir(locales_dir)
    english, catalogs, native_names = _load_all(directory)
    if selection.language == DEFAULT_LANGUAGE:
        catalog: Mapping[str, str] = english
    else:
        catalog = catalogs.get(selection.language) or english
    return Translator(
        selection=selection,
        catalog=catalog,
        english=english,
        native_names=native_names,
    )
