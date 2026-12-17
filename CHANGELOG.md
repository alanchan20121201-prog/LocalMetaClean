# Changelog

All notable changes to this project are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and this project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.0] - 2026-12-17

### Added

- Tkinter desktop interface under `gui/` (launched with `python -m gui.app` or
  `python localmetaclean_gui.py`): file and folder selection, optional drag and
  drop through `tkinterdnd2`, metadata table with colour-coded risk levels,
  language selector (Auto, English, 繁體中文, 简体中文, 日本語), "Clean and Save As"
  with a per-file before/after summary, and a visible privacy statement.
- Shared presentation helpers (`core/messages.py`) so the CLI and GUI render the
  same localized labels, risk levels, warnings and errors.
- PyInstaller specification and Windows build script
  (`packaging/LocalMetaClean.spec`, `packaging/version_info.txt`,
  `packaging/build_windows.bat`) that produce a single-file `LocalMetaClean.exe`.
- GitHub Actions release workflow (`.github/workflows/release.yml`) that builds
  the executable on version tags (`v*`) and attaches it to the GitHub release.
- Short background article: `docs/why-localmetaclean.md` (English) and
  `docs/why-localmetaclean.zh-Hant.md` (Traditional Chinese).
- GUI tests that run under a virtual display in CI (skipped automatically when
  Tk or a display is unavailable).

### Changed

- The CLI is now a thin wrapper around the same `core` API as the GUI; test
  coverage expanded to the locale fallback rules, PDF XMP, page-level XMP,
  `/PieceInfo`, incremental update detection and output naming.

## [0.1.0] - 2026-12-17

### Added

- Core metadata engine (`core/`): EXIF (including GPS, owner and serial
  numbers, Windows XP tags, MakerNote), PNG text chunks, JPEG comments, XMP
  presence and ICC profile size for JPG, PNG and WebP; document information,
  catalog XMP, page XMP, `/PieceInfo` and incremental update history for PDF.
- Risk classification with high-risk flags for GPS, author/owner names,
  serial numbers, custom PDF information fields, XMP and revision history.
- Metadata cleaning that writes a new copy and never touches the original
  file, with before/after comparison, retained-field reporting and warning
  codes (JPEG re-encode, WebP re-encode, retained ICC profile, PDF rewrite).
- Command-line interface (`cli/main.py`, standard-library `argparse`):
  `inspect` and `clean` subcommands, single file and batch processing
  (folders, `--recursive`), `--json`, `--overwrite`, `--no-color` and
  `--lang auto|en|zh-Hant|zh-Hans|ja`.
- Localization resources `locales/en.json`, `locales/zh-Hant.json`,
  `locales/zh-Hans.json`, `locales/ja.json`; system language detection without
  network access; whole-language fallback to English when a catalog is
  incomplete.
- Error handling with stable codes for unsupported formats, format/extension
  mismatch, corrupted files, animated images, encrypted PDFs, missing files,
  permission problems and write failures.
- pytest suite covering core behaviour, CLI output, generated sample files,
  error cases and localization fallback; GitHub Actions CI with ruff lint and
  a test matrix on Ubuntu and Windows.
