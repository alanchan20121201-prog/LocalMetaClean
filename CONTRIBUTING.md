# Contributing to LocalMetaClean

Thank you for taking the time to help. This document explains how to set up a
development environment, what the project's hard rules are and how to add
fields, formats and languages without breaking the privacy promise.

## Hard rules

These rules are not negotiable for any pull request:

- The application must never make network requests, upload files, collect
  telemetry or include advertising. `tests/test_no_network.py` scans the
  application code for network imports and URLs.
- All file processing happens locally, in `core/`, which must stay independent
  of the UI.
- Code identifiers, file names, comments and commit messages are written in
  English. User-visible text lives only in `locales/*.json`; never hardcode
  display strings in Python code.
- Every locale must contain every key from `en.json` with the same
  placeholders. An incomplete locale is not shown at all: the application falls
  back to English as a whole (enforced by `tests/test_i18n.py`).
- Do not claim in documentation that the tool is legally compliant or that it
  removes *all* metadata. Describe exactly what is covered and what is not.
- Keep the scope of version 1.x: no image compression features, no format
  conversion, no cloud, no accounts, no payments, no AI APIs, no Office
  documents, no video and no HEIC.

## Development setup

LocalMetaClean requires Python 3.11 or newer. Tkinter is part of the standard
installation on Windows and macOS. On Debian/Ubuntu install it with
`sudo apt-get install python3-tk`.

```bash
git clone <your fork>
cd LocalMetaClean
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

Optional drag and drop support in the GUI: `python -m pip install -e ".[gui]"`
(installs `tkinterdnd2`).

## Running the application

```bash
python -m cli.main inspect sample.jpg --lang auto
python -m cli.main clean sample.jpg -o cleaned --lang en
python -m gui.app
```

On Linux without a desktop, run the GUI under `xvfb-run -a python -m gui.app`.

## Tests and lint

```bash
python -m pytest
ruff check .
```

The GUI tests create real Tk windows. They are skipped automatically when
Tkinter or a display is not available. On a headless Linux machine run the
whole suite with `xvfb-run -a python -m pytest` (this is what CI does).

When adding behaviour, add tests next to the existing ones:

- `tests/conftest.py` builds sample JPEG, PNG, WebP and PDF files on the fly.
  Please reuse those factories instead of committing binary fixtures.
- `tests/test_image.py` and `tests/test_pdf.py` cover reading, cleaning and
  error handling.
- `tests/test_i18n.py` contains the language fallback tests; if you change
  `core/i18n.py`, keep them meaningful.
- `tests/test_cli.py` exercises the command line through `cli.main.main()`.

## Adding a metadata field

1. Add the stable field key (for example `exif.new_field`) and its risk level
   to `core/risk.py`.
2. Extract the value in `core/exif.py`, `core/image.py` or `core/pdf.py`.
   Keep extraction pure and free of UI code.
3. Add the label to `fields.<key>` in **all** locale files.
4. Add a test in `tests/test_image.py` or `tests/test_pdf.py` that creates a
   sample file and asserts the field is detected and removed.

Fields that are not covered individually must still be removed by the cleaner.
If you find a field that survives cleaning, that is a bug: please open an issue
with a description of how to reproduce it (do not attach a real personal
photo; build a synthetic sample).

## Adding or changing a language

1. Copy `locales/en.json` to `locales/<code>.json` and translate every value.
2. Keep placeholders such as `{path}` and `{count}` exactly as they are; the
   order may change if the grammar requires it.
3. Add the language code to `SUPPORTED_LANGUAGES` and `LANGUAGE_CHOICES` in
   `core/i18n.py`, and extend `_CHINESE_SUBTAGS` / `match_language()` if the
   language needs special regional matching.
4. Run the tests. `tests/test_i18n.py` checks that each locale has exactly the
   same keys as English, that no value is empty and that placeholders match.
5. Update the language list in `README.md` and `README.zh-Hant.md`.

Translation quality matters more than speed. Japanese UI text is written in
Japanese; code identifiers and file names stay in English.

## Pull requests

- Keep changes focused and small; one feature or fix per pull request.
- Use conventional, descriptive English commit messages, for example:
  `core: detect page-level XMP metadata`, `gui: add folder picker`,
  `docs: clarify PDF limitations`.
- Update `CHANGELOG.md` under `[Unreleased]`.
- Run `ruff check .` and `python -m pytest` before opening the pull request.
- Describe manual verification, especially for GUI changes: state the Windows
  version used (Windows 10 or 11) and what you clicked through.
- Screenshots are welcome for GUI changes, but make sure they contain no real
  personal metadata or file paths if you post them publicly.

## Manual test checklist for the Windows GUI

Before a release, test the built `LocalMetaClean.exe` on Windows 10 and 11:

1. Double-click `dist\LocalMetaClean.exe`; the window opens with the privacy
   banner and the language selector on "Auto".
2. Add a JPEG with GPS data, a transparent PNG and a PDF; check that
   high-risk fields are shown in red and the risk summary is correct.
3. Use "Clean and Save As...", choose a folder, and confirm the summary lists
   removed/retained fields and that the original files are unchanged.
4. Try a `.heic` file, a truncated JPEG and an encrypted PDF: the error messages
   must be clear and localized.
5. Switch the language to each available option and back to "Auto".
6. (If built with `tkinterdnd2`) drag files and a folder onto the window.

## Release process

Releases are made from version tags. The tag name must match the version in
`pyproject.toml`, `core/__init__.py` and `packaging/version_info.txt`
(`v0.2.0`, for example). Pushing the tag runs
`.github/workflows/release.yml`, which runs the tests, builds the executable
with PyInstaller on `windows-latest` and attaches `LocalMetaClean.exe` to the
GitHub release. Update `CHANGELOG.md` and both READMEs before tagging.

## Code of conduct

Be respectful and constructive. English is the working language for code and
issues, but bug reports written in Traditional Chinese, Simplified Chinese or
Japanese are welcome.
