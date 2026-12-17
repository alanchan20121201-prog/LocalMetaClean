"""High-level, UI-independent API used by both the CLI and the GUI."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterable
from pathlib import Path

from .errors import (
    DirectoryInputError,
    InputNotFoundError,
    OutputPathError,
    OutputWriteError,
    PermissionDeniedError,
)
from .formats import (
    IMAGE_EXTENSION_FORMATS,
    KIND_IMAGE,
    KIND_PDF,
    detect_kind,
    is_supported_path,
)
from .image import clean_image, read_image_metadata
from .models import CleanResult, Inspection
from .pdf import clean_pdf, read_pdf_metadata

_MAX_OUTPUT_ATTEMPTS = 10000


def _require_input_file(path: Path) -> None:
    if not path.exists():
        raise InputNotFoundError(detail=str(path))
    if path.is_dir():
        raise DirectoryInputError(detail=str(path))


def inspect_file(path: str | os.PathLike[str]) -> Inspection:
    """Read metadata and risk information for one file without changing it."""
    file_path = Path(path)
    kind = detect_kind(file_path)
    _require_input_file(file_path)
    try:
        if kind == KIND_IMAGE:
            items = read_image_metadata(file_path)
            fmt = IMAGE_EXTENSION_FORMATS.get(file_path.suffix.lower(), "IMAGE")
        else:
            items = read_pdf_metadata(file_path)
            fmt = "PDF"
    except PermissionError as exc:
        raise PermissionDeniedError(detail=str(file_path)) from exc
    return Inspection(path=file_path, kind=kind, format=fmt, items=tuple(items))


def _same_path(first: Path, second: Path) -> bool:
    return os.path.normcase(os.path.abspath(str(first))) == os.path.normcase(
        os.path.abspath(str(second))
    )


def choose_output_path(
    source: str | os.PathLike[str],
    output_dir: str | os.PathLike[str],
    *,
    overwrite: bool = False,
) -> Path:
    """Pick ``<stem>_clean<suffix>`` in *output_dir* without touching *source*.

    Existing files are skipped by adding a numeric suffix unless *overwrite*
    is true. The result is never the source file itself.
    """
    src = Path(source)
    directory = Path(output_dir)
    base_name = f"{src.stem}_clean{src.suffix}"
    candidate = directory / base_name
    if overwrite and not _same_path(candidate, src):
        return candidate
    if not candidate.exists() and not _same_path(candidate, src):
        return candidate
    for counter in range(1, _MAX_OUTPUT_ATTEMPTS + 1):
        candidate = directory / f"{src.stem}_clean_{counter}{src.suffix}"
        if candidate.exists() or _same_path(candidate, src):
            continue
        return candidate
    raise OutputPathError(detail=f"no free output name for {src.name}")


def clean_file(
    path: str | os.PathLike[str],
    output_dir: str | os.PathLike[str],
    *,
    overwrite: bool = False,
) -> CleanResult:
    """Clean one file into *output_dir*, keeping the original untouched."""
    source = Path(path)
    before = inspect_file(source)

    directory = Path(output_dir)
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise OutputWriteError(detail=f"{directory}: {exc}") from exc
    if not directory.is_dir():
        raise OutputWriteError(detail=str(directory))

    output = choose_output_path(source, directory, overwrite=overwrite)

    try:
        descriptor, temp_name = tempfile.mkstemp(
            prefix=".localmetaclean-", suffix=".tmp", dir=str(directory)
        )
        os.close(descriptor)
    except OSError as exc:
        raise OutputWriteError(detail=f"{directory}: {exc}") from exc
    temp_path = Path(temp_name)

    try:
        try:
            if before.kind == KIND_IMAGE:
                warnings = clean_image(source, temp_path)
            elif before.kind == KIND_PDF:
                warnings = clean_pdf(source, temp_path)
            else:  # pragma: no cover - detect_kind only returns the two kinds
                raise OutputWriteError(detail=f"unexpected kind: {before.kind}")
        except PermissionError as exc:
            raise PermissionDeniedError(detail=str(source)) from exc
        try:
            os.replace(temp_path, output)
        except OSError as exc:
            raise OutputWriteError(detail=f"{output}: {exc}") from exc
    finally:
        try:
            if temp_path.exists():
                temp_path.unlink()
        except OSError:
            pass

    after = inspect_file(output)
    after_keys = {item.key for item in after.items}
    removed = tuple(item for item in before.items if item.key not in after_keys)
    return CleanResult(
        source=source,
        output=output,
        before=before,
        after=after,
        removed=removed,
        remaining=after.items,
        warnings=tuple(warnings),
    )


def expand_input_paths(
    paths: Iterable[str | os.PathLike[str]], *, recursive: bool = False
) -> list[Path]:
    """Expand directories to supported files; keep explicit file paths as-is.

    Explicitly named unsupported or missing files are kept so that the caller
    can report a clear error for them. Directories silently contribute only
    their supported files.
    """
    results: list[Path] = []
    seen: set[str] = set()

    def add(candidate: Path) -> None:
        key = os.path.normcase(os.path.abspath(str(candidate)))
        if key not in seen:
            seen.add(key)
            results.append(candidate)

    for raw in paths:
        candidate = Path(raw)
        if candidate.is_dir():
            iterator = candidate.rglob("*") if recursive else candidate.glob("*")
            for child in sorted(iterator):
                if child.is_file() and is_supported_path(child):
                    add(child)
        else:
            add(candidate)
    return results
