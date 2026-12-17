"""Tests for the high-level API: output naming, batching and error handling."""

from __future__ import annotations

from pathlib import Path

import pytest

from core.api import (
    choose_output_path,
    clean_file,
    expand_input_paths,
    inspect_file,
)
from core.errors import DirectoryInputError, InputNotFoundError, UnsupportedFormatError


def test_choose_output_path_adds_suffix(tmp_path: Path) -> None:
    source = tmp_path / "photo.jpg"
    source.write_bytes(b"x")
    output = choose_output_path(source, tmp_path / "out")
    assert output == tmp_path / "out" / "photo_clean.jpg"


def test_choose_output_path_avoids_existing_files(tmp_path: Path) -> None:
    source = tmp_path / "photo.jpg"
    source.write_bytes(b"x")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    (out_dir / "photo_clean.jpg").write_bytes(b"existing")
    assert choose_output_path(source, out_dir).name == "photo_clean_1.jpg"
    (out_dir / "photo_clean_1.jpg").write_bytes(b"existing")
    assert choose_output_path(source, out_dir).name == "photo_clean_2.jpg"


def test_choose_output_path_with_overwrite(tmp_path: Path) -> None:
    source = tmp_path / "photo.jpg"
    source.write_bytes(b"x")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    existing = out_dir / "photo_clean.jpg"
    existing.write_bytes(b"existing")
    assert choose_output_path(source, out_dir, overwrite=True) == existing


def test_choose_output_path_never_returns_source(tmp_path: Path) -> None:
    source = tmp_path / "photo.jpg"
    source.write_bytes(b"x")
    output = choose_output_path(source, tmp_path)
    assert output != source
    assert output.name == "photo_clean.jpg"


def test_clean_file_creates_output_directory(exif_jpeg, tmp_path: Path) -> None:
    source = exif_jpeg()
    output_dir = tmp_path / "new" / "nested" / "out"
    result = clean_file(source, output_dir)
    assert output_dir.is_dir()
    assert result.output.parent == output_dir


def test_clean_file_numbers_repeated_outputs(exif_jpeg, tmp_path: Path) -> None:
    source = exif_jpeg()
    out_dir = tmp_path / "out"
    first = clean_file(source, out_dir)
    second = clean_file(source, out_dir)
    third = clean_file(source, out_dir)
    assert first.output.name == "photo_clean.jpg"
    assert second.output.name == "photo_clean_1.jpg"
    assert third.output.name == "photo_clean_2.jpg"
    for result in (first, second, third):
        assert result.output.is_file()


def test_clean_file_overwrite_replaces_existing_output(exif_jpeg, tmp_path: Path) -> None:
    source = exif_jpeg()
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    stale = out_dir / "photo_clean.jpg"
    stale.write_bytes(b"stale")

    result = clean_file(source, out_dir, overwrite=True)

    assert result.output == stale
    assert stale.read_bytes() != b"stale"
    assert [path.name for path in out_dir.iterdir()] == ["photo_clean.jpg"]
    assert inspect_file(stale).items == ()


def test_clean_file_in_same_directory_keeps_source(exif_jpeg, tmp_path: Path) -> None:
    source = exif_jpeg()
    original = source.read_bytes()
    result = clean_file(source, tmp_path)
    assert result.output == tmp_path / "photo_clean.jpg"
    assert result.output != source
    assert source.read_bytes() == original


def test_clean_file_result_can_be_serialized(exif_jpeg, tmp_path: Path) -> None:
    result = clean_file(exif_jpeg(), tmp_path / "out")
    payload = result.to_dict()
    assert payload["source"].endswith("photo.jpg")
    assert payload["output"].endswith("photo_clean.jpg")
    assert payload["removed_count"] == len(payload["removed"]) > 0
    assert payload["after"]["fields"] == []
    assert payload["before"]["risk"]["highest"] == "high"
    assert "jpeg_reencoded" in payload["warnings"]


def test_expand_input_paths_skips_unsupported_files_in_folders(tmp_path: Path) -> None:
    root = tmp_path / "batch"
    (root / "nested").mkdir(parents=True)
    (root / "a.jpg").write_bytes(b"x")
    (root / "b.pdf").write_bytes(b"x")
    (root / "notes.txt").write_bytes(b"x")
    (root / "nested" / "c.png").write_bytes(b"x")

    top_level = expand_input_paths([root])
    assert [path.name for path in top_level] == ["a.jpg", "b.pdf"]

    recursive = expand_input_paths([root], recursive=True)
    assert [path.name for path in recursive] == ["a.jpg", "b.pdf", "c.png"]


def test_expand_input_paths_keeps_explicit_unsupported_paths(tmp_path: Path) -> None:
    explicit = tmp_path / "notes.txt"
    explicit.write_bytes(b"x")
    files = expand_input_paths([explicit, explicit])
    assert files == [explicit]


def test_expand_input_paths_deduplicates(tmp_path: Path) -> None:
    image = tmp_path / "a.jpg"
    image.write_bytes(b"x")
    assert expand_input_paths([image, image, tmp_path]) == [image]


def test_inspect_file_directory_with_supported_suffix(tmp_path: Path) -> None:
    directory = tmp_path / "folder.jpg"
    directory.mkdir()
    with pytest.raises(DirectoryInputError):
        inspect_file(directory)


def test_inspect_file_missing_path(tmp_path: Path) -> None:
    with pytest.raises(InputNotFoundError):
        inspect_file(tmp_path / "missing.png")


def test_inspect_file_unsupported_before_existence_check(tmp_path: Path) -> None:
    with pytest.raises(UnsupportedFormatError):
        inspect_file(tmp_path / "missing.heic")


def test_clean_file_refuses_directory(tmp_path: Path) -> None:
    directory = tmp_path / "folder.pdf"
    directory.mkdir()
    with pytest.raises(DirectoryInputError):
        clean_file(directory, tmp_path / "out")
    assert not (tmp_path / "out").exists()
