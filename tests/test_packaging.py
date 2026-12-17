"""Repository-level deliverable checks (version, docs, CI, packaging)."""

from __future__ import annotations

import tomllib

from core import __version__
from tests.conftest import PROJECT_ROOT

REQUIRED_FILES = (
    "LICENSE",
    "README.md",
    "README.zh-Hant.md",
    "CONTRIBUTING.md",
    "CHANGELOG.md",
    "pyproject.toml",
    ".github/workflows/ci.yml",
    ".github/workflows/release.yml",
    "packaging/LocalMetaClean.spec",
    "packaging/version_info.txt",
    "packaging/build_windows.bat",
    "docs/why-localmetaclean.md",
)


def test_required_repository_files_exist() -> None:
    missing = [name for name in REQUIRED_FILES if not (PROJECT_ROOT / name).is_file()]
    assert missing == []


def test_version_is_consistent() -> None:
    pyproject = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["version"] == __version__
    changelog = (PROJECT_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert __version__ in changelog
    version_info = (PROJECT_ROOT / "packaging" / "version_info.txt").read_text(encoding="utf-8")
    assert f"'{__version__}'" in version_info


def test_pyinstaller_spec_bundles_locales() -> None:
    spec = (PROJECT_ROOT / "packaging" / "LocalMetaClean.spec").read_text(encoding="utf-8")
    assert "locales" in spec
    assert "localmetaclean_gui.py" in spec
    assert "LocalMetaClean" in spec


def test_ci_runs_lint_and_tests() -> None:
    ci = (PROJECT_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "ruff check" in ci
    assert "pytest" in ci


def test_license_is_mit() -> None:
    license_text = (PROJECT_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "MIT License" in license_text
    assert "Permission is hereby granted" in license_text


def test_readme_languages_cover_same_top_level_sections() -> None:
    english = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    traditional = (PROJECT_ROOT / "README.zh-Hant.md").read_text(encoding="utf-8")
    english_sections = [line for line in english.splitlines() if line.startswith("## ")]
    chinese_sections = [line for line in traditional.splitlines() if line.startswith("## ")]
    assert len(english_sections) == len(chinese_sections)
    assert len(english_sections) >= 8
