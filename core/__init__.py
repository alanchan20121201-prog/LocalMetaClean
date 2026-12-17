"""LocalMetaClean core: metadata inspection, risk classification and cleaning.

This package is UI independent. The CLI and the Tkinter GUI both call the
public functions exported here, so the behaviour is identical in both.
"""

from __future__ import annotations

__version__ = "0.2.0"

from .api import (
    choose_output_path,
    clean_file,
    expand_input_paths,
    inspect_file,
)
from .errors import (
    AnimatedImageError,
    CorruptedFileError,
    DirectoryInputError,
    EncryptedPdfError,
    FormatMismatchError,
    InputNotFoundError,
    LocaleDataError,
    MetaCleanError,
    OutputPathError,
    OutputWriteError,
    PermissionDeniedError,
    UnknownLanguageError,
    UnsupportedFormatError,
)
from .models import (
    CleanResult,
    Inspection,
    MetadataItem,
    RiskLevel,
    RiskSummary,
    sort_items_by_risk,
    summarize_items,
)
from .risk import classify_field

__all__ = [
    "__version__",
    "AnimatedImageError",
    "CleanResult",
    "CorruptedFileError",
    "DirectoryInputError",
    "EncryptedPdfError",
    "FormatMismatchError",
    "InputNotFoundError",
    "Inspection",
    "LocaleDataError",
    "MetaCleanError",
    "MetadataItem",
    "OutputPathError",
    "OutputWriteError",
    "PermissionDeniedError",
    "RiskLevel",
    "RiskSummary",
    "UnknownLanguageError",
    "UnsupportedFormatError",
    "choose_output_path",
    "classify_field",
    "clean_file",
    "expand_input_paths",
    "inspect_file",
    "sort_items_by_risk",
    "summarize_items",
]
