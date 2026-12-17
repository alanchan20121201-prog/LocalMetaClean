# LocalMetaClean

**Inspect and remove file metadata before you share — entirely on your computer.**

[![CI](https://github.com/alanchan20121201-prog/LocalMetaClean/actions/workflows/ci.yml/badge.svg)](https://github.com/alanchan20121201-prog/LocalMetaClean/actions/workflows/ci.yml)
[![Release](https://github.com/alanchan20121201-prog/LocalMetaClean/actions/workflows/release.yml/badge.svg)](https://github.com/alanchan20121201-prog/LocalMetaClean/actions/workflows/release.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

LocalMetaClean is a free, open-source (MIT) tool for Windows and any system with
Python. It shows the hidden metadata inside JPG, PNG, WebP and PDF files, marks
the privacy risks, and writes a cleaned copy while leaving the original file
untouched. It never uploads files, never connects to the network and collects
no personal data.

繁體中文說明：[README.zh-Hant.md](README.zh-Hant.md)

## What is LocalMetaClean?

Photos carry GPS coordinates, camera serial numbers, the time they were taken and
sometimes the owner's name. PDFs carry an author, the software that produced them,
custom company fields, XMP packets and, after several edits, a recoverable history
of earlier revisions. LocalMetaClean makes that invisible layer visible and gives
you a one-step way to remove it before sending a file to a chat group, a school
portal, a client or a shared drive.

The project has two front ends that share one engine:

- A command-line interface (`cli/main.py`) built with the standard-library
  `argparse` module, suitable for single files and batches of folders.
- A Tkinter desktop window (`gui/app.py`) with file and folder pickers, optional
  drag and drop (`tkinterdnd2`), a colour-coded metadata table and a language
  selector. It can be packaged as a single Windows executable.

Version status: **v0.1.0** introduced the core engine and the CLI. **v0.2.0** adds
the desktop GUI, the PyInstaller packaging and the tagged release workflow. See
[CHANGELOG.md](CHANGELOG.md).

## Privacy promise

- **100% local processing.** Files are opened, inspected and rewritten only on
  this computer. Nothing is uploaded.
- **No network access.** The application code contains no HTTP client, no socket
  code and no URL. A unit test (`tests/test_no_network.py`) scans the application
  source for network imports and URLs.
- **No accounts, no telemetry, no advertising, no AI APIs.** There is no update
  check, no usage counter and no crash reporting.
- **The original is never modified.** Cleaning always writes a new file named
  `<name>_clean<ext>` (or adds a number when that name already exists).
- The privacy statement is also shown at the top of the GUI and at the end of
  `--help` in the CLI.

## Supported formats and metadata coverage

Input extensions: `.jpg`, `.jpeg`, `.png`, `.webp`, `.pdf` (case-insensitive).
The file content must match the extension; a PNG renamed to `.jpg` is rejected
with a clear error. Other formats such as HEIC, GIF, TIFF, BMP, Office documents,
video or RAW are rejected as unsupported.

Image metadata read and displayed (JPG, PNG, WebP):

| Area | Fields |
| --- | --- |
| Location | GPS latitude and longitude, GPS altitude, GPS date/time (UTC), GPS processing method |
| Time | Date taken (`DateTimeOriginal`), date digitised, file change date (`DateTime`) |
| Device | Camera make and model, lens make and model, host computer, MakerNote (size in bytes) |
| Identity | Author (`Artist`), camera owner name, camera serial number, lens serial number, image unique ID, Windows XP author tag |
| Text | Image description, user comment, copyright, software, Windows XP title/comment/keywords/subject |
| PNG text chunks | `Author`/`Artist`, `Copyright`, `Software`; all other text keys are grouped as "Other PNG text fields" |
| Other containers | JPEG comment (COM segment), presence and size of an embedded XMP packet, ICC colour profile size |
| Everything else | Any non-technical EXIF tag that is not listed above is grouped as "Other EXIF fields" |

PDF metadata read and displayed:

| Area | Fields |
| --- | --- |
| Document information (`/Info`) | Title, Author, Subject, Keywords, Creator, Producer, CreationDate, ModDate, Trapped |
| Custom information | Any other `/Info` entry (for example `/Company`) is grouped as "Custom document information fields" |
| XMP | Catalog-level XMP packet (`/Metadata` on the document catalog), size in bytes |
| Page XMP | Number of pages that carry their own `/Metadata` XMP packet |
| Revision history | Presence of incremental update sections (trailer `/Prev`), reported with the number of `%%EOF` markers found in the file |
| Private application data | Number of `/PieceInfo` entries on the catalog and pages |

## Risk levels

Every displayed field receives one of three levels:

- **High** — GPS coordinates and altitude, author/artist (including the Windows XP
  author tag), camera owner name, camera and lens serial numbers, image unique ID,
  embedded image XMP, PNG author, PDF author, custom PDF information fields,
  document and page XMP, incremental revision history, `/PieceInfo`.
- **Medium** — camera and lens make/model, all displayed dates, image description,
  user comment, copyright, MakerNote, host computer, other XP tags, "other" EXIF
  and PNG text fields, PDF Title, Subject, Keywords, CreationDate and ModDate.
- **Low** — Software fields, GPS processing method, ICC colour profile (kept after
  cleaning), PDF Creator, Producer and Trapped.

The CLI prints `[High]`, `[Medium]` and `[Low]` tags and adds ANSI colour on
terminals that support it (`--no-color` disables colour; `NO_COLOR` is also
respected). The GUI shows high-risk rows in bold red and medium-risk rows in
orange, and shows the highest risk level in the file list.

## What cleaning does (and does not do)

Cleaning writes a new file; the source file is opened read-only and is verified
to be byte-for-byte unchanged in the tests. After writing, the output file is
inspected again and the result lists **removed fields**, **retained fields** and
warning codes.

- **JPEG**: the pixels are decoded and re-encoded without any metadata. EXIF,
  XMP and COM segments are not written. An EXIF orientation tag is applied to the
  pixels first, so the picture keeps its intended rotation without the tag. The
  original JPEG quantization tables and subsampling are reused (`quality="keep"`
  in Pillow), and the ICC colour profile and DPI value are carried over.
- **PNG**: all text chunks (including XMP) and eXIf data are dropped. Alpha
  transparency is preserved; palette images with transparency and colour-key
  transparency are converted to RGBA/LA so they still look the same. ICC profile
  and DPI are carried over.
- **WebP**: EXIF and XMP are dropped. A lossless file (VP8L) is saved lossless
  again; a lossy file is re-encoded at quality 95. ICC profile is carried over.
- **PDF**: the document is cloned with pypdf (pages, outlines and document
  structure are carried over), then the whole `/Info` dictionary, catalog
  `/Metadata` and `/PieceInfo`, page `/Metadata`, `/PieceInfo`, `/LastModified`
  and annotation `/Metadata`/`/PieceInfo` are removed. The result is written as a
  fresh file, which discards previous incremental revisions. pypdf adds no
  Producer entry of its own in this path.

Warnings you may see: `jpeg_reencoded`, `webp_reencoded`,
`icc_profile_retained`, `pdf_rewritten`. They are localized in the CLI and GUI.

Cleaning does **not**: change image dimensions (except for applying orientation),
convert between formats, compress images as a feature, edit document content,
or touch the original file.

## Limitations and disclaimer

This section is deliberately explicit. **LocalMetaClean does not claim legal
compliance with any privacy law and does not guarantee that every possible piece
of metadata has been removed.** It removes the fields listed above and verifies
that those fields are gone from the output. Known limits of version 0.2.0:

- **Not individually listed but removed**: technical EXIF tags (orientation,
  resolution, exposure settings, etc.) are removed by the image cleaner but are
  not shown in the inspection table. XMP packets are detected and removed as a
  whole; their internal properties (creator, history, rights) are not parsed or
  displayed. ICC profiles are intentionally retained, because they describe
  colour, not a person.
- **EXIF/XMP on PDF objects other than the catalog, pages and annotations**
  (for example font-level `/Metadata` streams) is not inspected or specifically
  stripped. Embedded files/attachments, form fields, layers and JavaScript are
  not examined and may contain metadata of their own.
- **Digital signatures**: rewriting a PDF invalidates existing signatures.
  Password-protected PDFs are rejected. A PDF encrypted with an empty user
  password is decrypted and processed only when its encryption type is
  supported by the installed pypdf dependencies (AES-encrypted PDFs need the
  optional `cryptography` package, which is not bundled with the executable).
- **Revision history detection** relies on the trailer `/Prev` entry. The
  reported count of sections is a heuristic based on `%%EOF` markers in the file.
- **Image re-encoding is lossy for JPEG and lossy WebP** even though the visual
  quality is kept as high as Pillow allows. File size can change. Animated PNG
  and animated WebP files are rejected, not cleaned.
- **Unsupported formats**: HEIC, AVIF, GIF, TIFF, BMP, RAW, SVG, Office documents,
  video, audio and everything else outside JPG/PNG/WebP/PDF. The tool is not a
  general-purpose metadata editor.
- **Content is not private just because metadata is**: visible text in a photo or
  PDF, watermarks, pixels themselves, and metadata added later by a website or
  chat application are outside the scope of this tool.
- Very large images may hit Pillow's decompression-bomb limit and be reported as
  unreadable. Files whose extension does not match their content are rejected.
- The `--json` output and the localized text are provided as-is; the project is
  maintained by volunteers and comes with no warranty (see [LICENSE](LICENSE)).

If you need a formal compliance statement or forensic deletion guarantee, do not
rely on this tool; consult an appropriate professional.

## Requirements and installation

- Python **3.11 or newer**.
- [Pillow](https://python-pillow.org/) 10 or newer for images.
- [pypdf](https://pypdf.readthedocs.io/) 5 or newer for PDFs.
- Tkinter for the GUI (included with the official Windows and macOS Python
  installers; on Debian/Ubuntu install `python3-tk`).
- Optional: `tkinterdnd2` for drag and drop.

From a source checkout:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate
python -m pip install -e ".[dev]"      # runtime + pytest + ruff
python -m pip install -e ".[gui]"      # optional drag and drop in the GUI
```

Alternatively `python -m pip install -r requirements-dev.txt`. The Windows
executable published on the releases page needs no Python installation at all.

## Command-line usage

Run the CLI from a source checkout with `python -m cli.main`, or as
`localmetaclean` after `pip install -e .`.

```bash
python -m cli.main inspect photo.jpg
python -m cli.main inspect ./photos report.pdf --recursive
python -m cli.main clean photo.jpg -o ./cleaned
python -m cli.main clean ./photos -o ./cleaned --recursive --lang zh-Hant
python -m cli.main inspect photo.jpg --json
```

Common options (both subcommands):

| Option | Meaning |
| --- | --- |
| `--lang auto\|en\|zh-Hant\|zh-Hans\|ja` | Interface language; default `auto` (system language) |
| `--json` | Machine-readable JSON with stable English keys |
| `--recursive` | Search folders recursively |
| `--no-color` | Disable ANSI colour (only used on colour terminals) |

`clean` also requires `-o/--output-dir` and accepts `--overwrite` (replace an
existing `<name>_clean<ext>` instead of adding a number). The output file is named
`<stem>_clean<suffix>`; if it exists, `_1`, `_2`, ... is appended.

Example of the human-readable output:

```text
File: photo.jpg
Type: JPEG image
Risk: High — 4 high, 5 medium, 2 low
  [High] GPS location (latitude, longitude): 25.033333, 121.500000
  [High] Author (Artist): Alice
  ...
Saved to: cleaned/photo_clean.jpg
Original left unchanged: photo.jpg
Removed fields: 10
Retained fields: 1
  [Low] ICC colour profile (bytes, kept after cleaning): 3144
Warnings:
  - JPEG image data was re-encoded using the original quantization tables; ...
```

Exit codes: `0` all processed successfully; `1` at least one file failed or no
supported files were found; `2` invalid usage (including an unsupported
`--lang` value).

## Desktop GUI

Start from a checkout:

```bash
python -m gui.app
# or
python localmetaclean_gui.py
```

Or double-click `LocalMetaClean.exe` (see the release section below). The window
shows a privacy banner, a file list on the left and a metadata table on the
right. Use **Add Files...** (multi-select) or **Add Folder...** (folders are
expanded recursively to supported files), or drag files/folders onto the window
when the build includes `tkinterdnd2`. Selecting a file inspects it and lists its
fields with the field name, value and risk level; high-risk rows are bold red.
**Clean and Save As...** asks for an output folder, cleans every listed file with
the same core API as the CLI, appends a per-file summary (removed fields, retained
fields, warnings) to the Results log, and shows a completion dialog. Files that
cannot be read show a localized error instead of a stack trace.

The language selector at the top right offers **Auto (system language)**,
English, 繁體中文, 简体中文 and 日本語; the default is Auto. Changing it rebuilds
the window text immediately without re-processing files.

## Languages and fallback

User-visible text lives only in `locales/en.json`, `locales/zh-Hant.json`,
`locales/zh-Hans.json` and `locales/ja.json`. No display string is hardcoded in
Python. Detection is local only: environment variables (`LANGUAGE`, `LC_ALL`,
`LC_MESSAGES`, `LANG`), the Windows UI-language LCID
(`GetUserDefaultUILanguage`) and the OS locale.

Resolution rules:

1. An explicit language is used if its catalog is **complete**. If it is not, the
   entire interface falls back to English.
2. `auto` tries the system tags in order. First an exact match (`zh-Hant`,
   `zh-Hans`), then primary-language matching: `ja-JP` → `ja`, `zh-TW`/`zh-HK`/
   `zh-MO` → `zh-Hant`, `zh-CN`/`zh-SG` → `zh-Hans`, `en-GB` → `en`. A bare `zh`
   without region or script resolves to `zh-Hans`; this is a documented project
   convention.
3. If no tag matches a supported language, English is used.
4. Completeness is checked key by key against `en.json`, including `{placeholder}`
   names. If a single key is missing, empty or has different placeholders, the
   **whole** language falls back to English. A half-translated interface is never
   displayed.

Tests cover `ja-JP` → `ja`, `zh-TW` → `zh-Hant`, `zh-CN` → `zh-Hans`, unsupported
languages → `en`, and a deliberately broken `ja.json` → the whole UI in English.

## Tests and continuous integration

```bash
python -m pytest
ruff check .
```

The tests build their own JPEG, PNG, WebP and PDF samples in temporary folders
(no binary fixtures are committed). They cover EXIF/GPS extraction and cleaning,
PNG text and alpha transparency, WebP lossless handling, PDF `/Info`/XMP/page
XMP/`/PieceInfo`/incremental updates, error cases (unsupported formats, format
mismatch, corrupted files, animated images, encrypted PDFs, missing files),
output naming, the CLI in every language mode, GUI behaviour under Tk, the
language fallback matrix, and the absence of network imports. GUI tests are
skipped automatically when Tkinter or a display is unavailable; on headless
Linux run `xvfb-run -a python -m pytest`.

GitHub Actions (`.github/workflows/ci.yml`) runs `ruff check .` and a pytest
matrix: Ubuntu with Python 3.11, 3.12 and 3.13 (under `xvfb-run`), plus Windows
with Python 3.12.

## Building the Windows executable

On Windows 10/11 with Python 3.11+ installed:

```bat
python -m pip install -e ".[build,gui]"
pyinstaller --noconfirm --clean packaging\LocalMetaClean.spec
```

or double-click `packaging\build_windows.bat`, which runs the same commands. The
result is a single file, `dist\LocalMetaClean.exe`, with the `locales/` folder
bundled inside; `tkinterdnd2` (including its tkdnd libraries) is bundled only if
it was installed in the build environment. The executable is windowed (no
console) and carries the version resource from `packaging/version_info.txt`.

Releases are automated: pushing a tag such as `v0.2.0` runs
`.github/workflows/release.yml`, which runs the tests, builds
`LocalMetaClean.exe` on `windows-latest` and attaches it to the GitHub release
together with the automatically generated source archives. The tag, the version
in `pyproject.toml`, `core/__init__.py` and `packaging/version_info.txt` must
match. Building and manual testing on a real Windows 10/11 machine is part of the
release checklist in [CONTRIBUTING.md](CONTRIBUTING.md).

## Project structure

```text
LocalMetaClean/
├── .github/workflows/ci.yml          lint + test on Ubuntu and Windows
├── .github/workflows/release.yml     tag -> build .exe -> GitHub release
├── core/                             pure engine, independent of any UI
│   ├── api.py                        inspect_file, clean_file, output naming, path expansion
│   ├── exif.py                       EXIF tag decoding (GPS, owner, XP tags, ...)
│   ├── image.py                      Pillow-based image reader and cleaner
│   ├── pdf.py                        pypdf-based PDF reader and cleaner
│   ├── risk.py                       field -> risk level table
│   ├── models.py                     MetadataItem, Inspection, CleanResult, RiskSummary
│   ├── errors.py                     error hierarchy with stable codes
│   ├── formats.py                    supported extensions
│   ├── i18n.py                       locale loading, language matching, fallback
│   └── messages.py                   localized presentation helpers
├── cli/main.py                       argparse CLI (`inspect`, `clean`)
├── gui/app.py                        Tkinter window (and `localmetaclean_gui.py` launcher)
├── locales/en.json, zh-Hant.json, zh-Hans.json, ja.json
├── tests/                            pytest suite (core-focused)
├── packaging/LocalMetaClean.spec     PyInstaller one-file spec
├── packaging/version_info.txt        Windows version resource
├── packaging/build_windows.bat       one-command Windows build
├── docs/why-localmetaclean.md        background article (also in zh-Hant)
├── README.md, README.zh-Hant.md
├── CONTRIBUTING.md, CHANGELOG.md, LICENSE
└── pyproject.toml, requirements.txt, requirements-dev.txt
```

## Contributing and versioning

Contributions are welcome: bug reports, translations, new metadata fields and
improvements to the tests. Read [CONTRIBUTING.md](CONTRIBUTING.md) first; it
explains the hard rules (English identifiers and commit messages, all UI text in
locale files, no network code, complete translations only), how to add a field
and how to add a language. Changes are recorded in [CHANGELOG.md](CHANGELOG.md)
following Keep a Changelog and Semantic Versioning. In short:

- `fix:` patches and small features are released as `0.2.x`.
- New metadata coverage or interface features go into a minor release (`0.3.0`).
- Version 1.0 is reserved for a stable CLI/GUI contract and a reviewed metadata
  coverage list.

## License

LocalMetaClean is released under the [MIT License](LICENSE). You may use, copy,
modify and redistribute it, including commercially, provided the copyright
notice and permission notice are kept. The software is provided "as is", without
warranty of any kind; see the LICENSE file for the full text.
