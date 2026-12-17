"""Tests for the argparse command-line interface."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

import cli.main as cli_main
from tests.conftest import LOCALES_DIR


def _run(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, str, str]:
    code = cli_main.main(argv)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _json(out: str) -> dict[str, Any]:
    return json.loads(out)


def _locale(language: str) -> dict[str, Any]:
    return json.loads((LOCALES_DIR / f"{language}.json").read_text(encoding="utf-8"))


def _prefix(template: str) -> str:
    return template.split("{", 1)[0]


# --------------------------------------------------------------- inspect
def test_inspect_json_output(exif_jpeg, capsys) -> None:
    path = exif_jpeg()
    code, out, err = _run(["inspect", str(path), "--lang", "en", "--json"], capsys)
    assert code == 0
    assert err == ""
    payload = _json(out)
    assert payload["tool"] == "LocalMetaClean"
    assert payload["version"] == "0.2.0"
    assert payload["language"] == "en"
    assert payload["command"] == "inspect"
    result = payload["results"][0]
    assert result["ok"] is True
    assert result["kind"] == "image"
    assert result["format"] == "JPEG"
    assert result["risk"]["highest"] == "high"
    keys = {field["key"]: field for field in result["fields"]}
    assert keys["exif.gps"]["risk"] == "high"
    assert keys["exif.artist"]["value"] == "Alice"


def test_inspect_human_output_english(exif_jpeg, capsys) -> None:
    path = exif_jpeg()
    code, out, err = _run(["inspect", str(path), "--lang", "en", "--no-color"], capsys)
    assert code == 0
    assert err == ""
    assert "File:" in out
    assert "Type: JPEG image" in out
    assert "Risk: High" in out
    assert "[High] Author (Artist): Alice" in out
    assert "[High] GPS location (latitude, longitude): 25.033333, 121.500000" in out
    assert "Inspected 1 file(s); 0 failed." in out


def test_inspect_human_output_localized(exif_jpeg, capsys) -> None:
    path = exif_jpeg()
    code, out, _ = _run(["inspect", str(path), "--lang", "zh-Hant", "--no-color"], capsys)
    assert code == 0
    data = _locale("zh-Hant")
    assert _prefix(data["cli"]["file_header"]) in out
    assert data["risk"]["high"] in out
    assert "File:" not in out
    assert data["fields"]["exif.gps"] in out


def test_clean_human_output_localized(webp_image, tmp_path: Path, capsys) -> None:
    path = webp_image()
    out_dir = tmp_path / "out"
    code, out, _ = _run(
        ["clean", str(path), "-o", str(out_dir), "--lang", "ja", "--no-color"], capsys
    )
    assert code == 0
    data = _locale("ja")
    assert _prefix(data["cli"]["saved_to"]) in out
    assert _prefix(data["cli"]["removed_count"]) in out
    assert _prefix(data["cli"]["warnings_header"]) in out


def test_auto_language_uses_environment(
    exif_jpeg, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LANG", "ja_JP.UTF-8")
    path = exif_jpeg()
    code, out, _ = _run(["inspect", str(path), "--json"], capsys)
    assert code == 0
    assert _json(out)["language"] == "ja"


def test_unsupported_system_language_falls_back_to_english(
    exif_jpeg, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LANG", "fr_FR.UTF-8")
    path = exif_jpeg()
    code, out, _ = _run(["inspect", str(path), "--lang", "auto", "--json"], capsys)
    assert code == 0
    assert _json(out)["language"] == "en"


def test_lang_option_before_subcommand(exif_jpeg, capsys) -> None:
    path = exif_jpeg()
    code, out, _ = _run(["--lang", "zh-Hans", "inspect", str(path), "--json"], capsys)
    assert code == 0
    assert _json(out)["language"] == "zh-Hans"


def test_lang_option_equals_form(exif_jpeg, capsys) -> None:
    path = exif_jpeg()
    code, out, _ = _run(["inspect", str(path), "--lang=zh-Hant", "--json"], capsys)
    assert code == 0
    assert _json(out)["language"] == "zh-Hant"


# ----------------------------------------------------------------- clean
def test_clean_writes_output_and_reports(exif_jpeg, tmp_path: Path, capsys) -> None:
    path = exif_jpeg()
    original = path.read_bytes()
    out_dir = tmp_path / "cleaned"

    code, out, err = _run(
        ["clean", str(path), "-o", str(out_dir), "--lang", "en", "--json"], capsys
    )

    assert code == 0
    assert err == ""
    payload = _json(out)
    result = payload["results"][0]
    assert result["ok"] is True
    output = Path(result["output"])
    assert output == out_dir / "photo_clean.jpg"
    assert output.is_file()
    assert path.read_bytes() == original
    assert result["removed_count"] > 0
    assert result["removed_count"] == len(result["removed"])
    assert result["remaining_count"] == 0
    assert "jpeg_reencoded" in result["warnings"]
    assert result["after"]["fields"] == []


def test_clean_creates_output_directory(exif_jpeg, tmp_path: Path, capsys) -> None:
    path = exif_jpeg()
    out_dir = tmp_path / "a" / "b" / "c"
    code, _, _ = _run(["clean", str(path), "-o", str(out_dir), "--lang", "en"], capsys)
    assert code == 0
    assert out_dir.is_dir()


def test_clean_overwrite_flag(exif_jpeg, tmp_path: Path, capsys) -> None:
    path = exif_jpeg()
    out_dir = tmp_path / "out"
    _, out_first, _ = _run(
        ["clean", str(path), "-o", str(out_dir), "--json", "--lang", "en"], capsys
    )
    _, out_second, _ = _run(
        ["clean", str(path), "-o", str(out_dir), "--overwrite", "--json", "--lang", "en"],
        capsys,
    )
    first = Path(_json(out_first)["results"][0]["output"])
    second = Path(_json(out_second)["results"][0]["output"])
    assert first == second
    assert first.name == "photo_clean.jpg"
    assert sorted(item.name for item in out_dir.iterdir()) == ["photo_clean.jpg"]


def test_batch_directory_recursive(png_image, pdf_document, tmp_path: Path, capsys) -> None:
    source = tmp_path / "incoming"
    (source / "nested").mkdir(parents=True)
    image_path = png_image("incoming/top.png")
    pdf_path = pdf_document("incoming/nested/doc.pdf", pages=1)
    (source / "readme.txt").write_text("ignored", encoding="utf-8")
    out_dir = tmp_path / "out"

    code, out, _ = _run(
        ["clean", str(source), "-o", str(out_dir), "--recursive", "--json", "--lang", "en"],
        capsys,
    )

    assert code == 0
    payload = _json(out)
    assert len(payload["results"]) == 2
    outputs = {Path(item["output"]).name for item in payload["results"]}
    assert outputs == {"top_clean.png", "doc_clean.pdf"}
    assert image_path.is_file() and pdf_path.is_file()


def test_batch_files_and_errors_partial_failure(
    exif_jpeg, pdf_document, tmp_path: Path, capsys
) -> None:
    good_image = exif_jpeg()
    good_pdf = pdf_document()
    bad = tmp_path / "notes.txt"
    bad.write_text("hello", encoding="utf-8")

    code, out, err = _run(
        [
            "inspect",
            str(good_image),
            str(bad),
            str(good_pdf),
            "--lang",
            "en",
            "--json",
        ],
        capsys,
    )

    assert code == 1
    payload = _json(out)
    assert len(payload["results"]) == 3
    statuses = [item["ok"] for item in payload["results"]]
    assert statuses == [True, False, True]
    error = payload["results"][1]["error"]
    assert error["code"] == "unsupported_format"
    assert "extension=.txt" in error["detail"]
    assert err == ""


def test_partial_failure_human_output_goes_to_stderr(exif_jpeg, tmp_path: Path, capsys) -> None:
    good = exif_jpeg()
    bad = tmp_path / "notes.txt"
    bad.write_text("hello", encoding="utf-8")

    code, out, err = _run(["inspect", str(good), str(bad), "--lang", "en"], capsys)

    assert code == 1
    assert "File:" in out
    assert "Error:" in err
    assert "Unsupported file format" in err
    assert "Inspected 1 file(s); 1 failed." in out


def test_corrupted_file_error_in_json(tmp_path: Path, capsys) -> None:
    bad = tmp_path / "broken.pdf"
    bad.write_bytes(b"%PDF-1.4\nnot a real pdf")
    code, out, _ = _run(["inspect", str(bad), "--json", "--lang", "en"], capsys)
    assert code == 1
    error = _json(out)["results"][0]["error"]
    assert error["code"] == "corrupted_file"


def test_no_supported_files_in_directory(tmp_path: Path, capsys) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / "note.txt").write_text("x", encoding="utf-8")
    code, out, err = _run(["inspect", str(empty), "--lang", "en"], capsys)
    assert code == 1
    assert out == ""
    assert "No supported files were found." in err


def test_clean_no_supported_files_in_json(tmp_path: Path, capsys) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    code, out, _ = _run(
        ["clean", str(empty), "-o", str(tmp_path / "out"), "--json", "--lang", "en"], capsys
    )
    assert code == 1
    payload = _json(out)
    assert payload["results"] == []
    assert payload["command"] == "clean"


# ---------------------------------------------------------------- usage
def test_invalid_language_exits_with_usage_code(exif_jpeg, capsys) -> None:
    path = exif_jpeg()
    code, out, err = _run(["inspect", str(path), "--lang", "fr"], capsys)
    assert code == 2
    assert out == ""
    assert "fr" in err
    assert "auto, en, zh-Hant, zh-Hans, ja" in err


def test_invalid_language_is_localized(exif_jpeg, capsys) -> None:
    path = exif_jpeg()
    code, _, err = _run(["inspect", str(path), "--lang", "fr", "--lang", "de"], capsys)
    assert code == 2
    assert "fr" in err or "de" in err


def test_help_is_localized(capsys) -> None:
    with pytest.raises(SystemExit) as error:
        cli_main.main(["--lang", "ja", "--help"])
    assert error.value.code == 0
    out = capsys.readouterr().out
    assert _prefix(_locale("ja")["cli"]["description"]) in out
    assert "Show this help message" not in out


def test_subcommand_help_is_localized(capsys) -> None:
    with pytest.raises(SystemExit) as error:
        cli_main.main(["--lang", "zh-Hant", "clean", "--help"])
    assert error.value.code == 0
    out = capsys.readouterr().out
    assert _locale("zh-Hant")["cli"]["clean_description"] in out
    assert _locale("zh-Hant")["cli"]["output_dir_help"] in out


def test_version_flag(capsys) -> None:
    with pytest.raises(SystemExit) as error:
        cli_main.main(["--version"])
    assert error.value.code == 0
    assert "0.2.0" in capsys.readouterr().out


def test_missing_required_output_dir_is_usage_error(exif_jpeg, capsys) -> None:
    path = exif_jpeg()
    with pytest.raises(SystemExit) as error:
        cli_main.main(["clean", str(path), "--lang", "en"])
    assert error.value.code == 2


def _raise_locale_error(*_args, **_kwargs):
    from core.errors import LocaleDataError

    raise LocaleDataError(detail="simulated missing locales")


def test_locale_resources_missing_is_reported(
    exif_jpeg, capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli_main, "load_translator", _raise_locale_error)
    code, _, err = _run(["inspect", str(exif_jpeg())], capsys)
    assert code == 1
    assert "simulated missing locales" in err


def test_locale_dir_can_be_copied_for_tests(tmp_path: Path) -> None:
    # Sanity check that tests that copy the locales directory stay in sync.
    destination = tmp_path / "copy"
    shutil.copytree(LOCALES_DIR, destination)
    assert sorted(p.name for p in destination.glob("*.json")) == [
        "en.json",
        "ja.json",
        "zh-Hans.json",
        "zh-Hant.json",
    ]
