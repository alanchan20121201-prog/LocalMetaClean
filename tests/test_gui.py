"""Tests for the Tkinter GUI shell (skipped when no display is available)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("tkinter")

import tkinter as tk  # noqa: E402

from core.models import CleanResult  # noqa: E402
from gui.app import App  # noqa: E402
from tests.conftest import LOCALES_DIR  # noqa: E402


def _display_available() -> bool:
    try:
        probe = tk.Tk()
    except Exception:
        return False
    probe.destroy()
    return True


if not _display_available():
    pytest.skip("Tk display is not available", allow_module_level=True)


def _locale(language: str) -> dict[str, Any]:
    return json.loads((LOCALES_DIR / f"{language}.json").read_text(encoding="utf-8"))


@pytest.fixture
def root():
    window = tk.Tk()
    window.withdraw()
    yield window
    window.destroy()


@pytest.fixture
def app(root):
    instance = App(root, language_choice="en")
    root.update()
    return instance


def _rows(tree) -> list[tuple[str, ...]]:
    return [tuple(str(value) for value in tree.item(row, "values")) for row in tree.get_children()]


def test_initial_state_shows_privacy_statement_and_prompt(app) -> None:
    english = _locale("en")
    assert app.language_choice == "en"
    assert app.files == []
    assert app.metadata_heading.cget("text") == english["gui"]["metadata_title"]
    assert app.meta_hint.cget("text") == english["gui"]["no_file_prompt"]
    assert app.log_lines == []


def test_default_language_choice_is_auto(root) -> None:
    instance = App(root)
    root.update()
    assert instance.language_choice == "auto"
    assert instance._language_labels[0] == instance.translator.t("gui.language_auto")
    assert instance._language_choices == list(("auto", "en", "zh-Hant", "zh-Hans", "ja"))


def test_add_paths_inspects_first_file(app, exif_jpeg, root) -> None:
    path = exif_jpeg()
    app.add_paths([str(path)])
    root.update()

    assert app.files == [path]
    assert app.current_path == path
    assert app.file_tree.get_children() != ()
    file_rows = _rows(app.file_tree)
    assert file_rows == [("photo.jpg", "High")]

    english = _locale("en")
    assert "photo.jpg" in app.metadata_heading.cget("text")
    assert _prefix(english["risk"]["summary"]).strip() in app.metadata_heading.cget("text")
    meta_rows = _rows(app.meta_tree)
    assert ("Author (Artist)", "Alice", "High") in meta_rows
    assert ("GPS location (latitude, longitude)", "25.033333, 121.500000", "High") in meta_rows
    assert ("Camera model", "EOS R5", "Medium") in meta_rows


def _prefix(template: str) -> str:
    return template.split("{", 1)[0].strip()


def test_clean_paths_writes_output_and_logs_summary(app, exif_jpeg, tmp_path: Path, root) -> None:
    path = exif_jpeg()
    app.add_paths([str(path)])
    root.update()

    results = app.clean_paths([path], tmp_path / "out")
    root.update()

    assert len(results) == 1
    assert isinstance(results[0], CleanResult)
    output = results[0].output
    assert output == tmp_path / "out" / "photo_clean.jpg"
    assert output.is_file()
    log = "\n".join(app.log_lines)
    assert "Removed fields:" in log
    assert "Author (Artist)" in log
    assert "Warning:" in log
    assert "→" in log


def test_clean_paths_logs_failure(app, tmp_path: Path, root) -> None:
    bad = tmp_path / "broken.pdf"
    bad.write_bytes(b"%PDF-1.4\nnot a real pdf")
    app.add_paths([str(bad)])
    root.update()
    assert bad in app.inspect_errors

    results = app.clean_paths([bad], tmp_path / "out")
    root.update()

    assert len(results) == 1
    assert isinstance(results[0], BaseException)
    assert any("Could not clean" in line for line in app.log_lines)
    outputs = list((tmp_path / "out").glob("*")) if (tmp_path / "out").exists() else []
    assert outputs == []


def test_clean_paths_with_empty_list(app) -> None:
    assert app.clean_paths([], "unused") == []


def test_invalid_file_shows_error_state(app, tmp_path: Path, root) -> None:
    bad = tmp_path / "broken.pdf"
    bad.write_bytes(b"%PDF-1.4\nnot a real pdf")
    app.add_paths([str(bad)])
    root.update()

    assert app.current_path == bad
    assert bad in app.inspect_errors
    assert app.meta_hint.cget("text").startswith("The file is damaged")
    assert _rows(app.file_tree) == [("broken.pdf", "Error")]
    assert _rows(app.meta_tree) == []
    assert any("Could not inspect" in line for line in app.log_lines)


def test_unsupported_file_shows_localized_error(app, tmp_path: Path, root) -> None:
    note = tmp_path / "notes.txt"
    note.write_text("hello", encoding="utf-8")
    app.add_paths([str(note)])
    root.update()
    assert note in app.inspect_errors
    assert "Unsupported file format" in app.meta_hint.cget("text")


def test_language_switch_rebuilds_interface(app, exif_jpeg, root) -> None:
    path = exif_jpeg()
    app.add_paths([str(path)])
    root.update()

    app.set_language("ja")
    root.update()

    japanese = _locale("ja")
    assert app.translator.language == "ja"
    assert app.root.title() == japanese["gui"]["window_title"]
    assert "photo.jpg" in app.metadata_heading.cget("text")
    assert _prefix(japanese["risk"]["summary"]) in app.metadata_heading.cget("text")
    meta_rows = _rows(app.meta_tree)
    assert (japanese["fields"]["exif.artist"], "Alice", japanese["risk"]["high"]) in meta_rows
    assert _rows(app.file_tree) == [("photo.jpg", japanese["risk"]["high"])]
    assert app.language_var.get() == japanese["_meta"]["native_name"]
    # The log is cleared rather than mixing two languages in one window.
    assert app.log_lines == []


def test_language_switch_to_traditional_chinese(app, png_image, root) -> None:
    path = png_image()
    app.add_paths([str(path)])
    root.update()
    app.set_language("zh-Hant")
    root.update()
    traditional = _locale("zh-Hant")
    meta_rows = _rows(app.meta_tree)
    assert (traditional["fields"]["png.author"], "Alice", traditional["risk"]["high"]) in meta_rows
    assert app.root.title() == traditional["gui"]["window_title"]


def test_remove_selected_and_clear_list(app, exif_jpeg, png_image, root) -> None:
    first = exif_jpeg()
    second = png_image()
    app.add_paths([str(first), str(second)])
    root.update()
    assert len(app.files) == 2

    app.file_tree.selection_set(app.file_tree.get_children()[0])
    app._remove_selected()
    root.update()
    assert app.files == [second]
    assert first not in app.inspections
    assert app.current_path == second

    app._clear_list()
    root.update()
    assert app.files == []
    assert app.current_path is None
    assert app.inspections == {}
    assert _rows(app.file_tree) == []
    assert app.meta_hint.cget("text") == _locale("en")["gui"]["no_file_prompt"]


def test_add_paths_expands_folders_and_skips_unsupported(app, png_image, tmp_path: Path, root) -> None:
    folder = tmp_path / "folder"
    folder.mkdir()
    image = png_image("folder/photo.png")
    (folder / "notes.txt").write_text("ignored", encoding="utf-8")

    app.add_paths([str(folder)])
    root.update()

    assert app.files == [image]


def test_add_paths_with_nothing_supported_logs_message(app, tmp_path: Path, root) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    app.add_paths([str(empty)])
    root.update()
    assert app.files == []
    assert app.log_lines == [_locale("en")["cli"]["no_files"]]


def test_selecting_another_file_shows_its_metadata(app, exif_jpeg, png_image, root) -> None:
    jpeg_path = exif_jpeg()
    png_path = png_image()
    app.add_paths([str(jpeg_path), str(png_path)])
    root.update()

    app.file_tree.selection_set(app.file_tree.get_children()[1])
    app._on_file_selected()
    root.update()

    assert app.current_path == png_path
    assert "Author (Artist)" not in [row[0] for row in _rows(app.meta_tree)]
    assert png_path in app.inspections
