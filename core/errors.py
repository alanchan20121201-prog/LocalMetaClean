"""Exception hierarchy for user-facing processing errors.

Every processing error carries a stable ``code``. The CLI and the GUI map that
code to the localized message ``errors.<code>`` from the JSON locale files,
so no English prose lives in this module. ``detail`` is an optional technical
hint (a file name, a tag name, an exception summary) that is appended to the
localized message and is never translated.
"""

from __future__ import annotations


class MetaCleanError(Exception):
    """Base class for all errors that are safe and useful to show to users."""

    code = "processing_failed"

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail
        message = self.code if not detail else f"{self.code}: {detail}"
        super().__init__(message)


class UnsupportedFormatError(MetaCleanError):
    code = "unsupported_format"


class FormatMismatchError(MetaCleanError):
    code = "format_mismatch"


class CorruptedFileError(MetaCleanError):
    code = "corrupted_file"


class AnimatedImageError(MetaCleanError):
    code = "animated_image_unsupported"


class EncryptedPdfError(MetaCleanError):
    code = "encrypted_pdf"


class InputNotFoundError(MetaCleanError):
    code = "file_not_found"


class PermissionDeniedError(MetaCleanError):
    code = "permission_denied"


class DirectoryInputError(MetaCleanError):
    code = "is_directory"


class OutputWriteError(MetaCleanError):
    code = "write_failed"


class OutputPathError(MetaCleanError):
    code = "output_same_as_input"


class LocaleDataError(MetaCleanError):
    code = "locale_data_invalid"


class UnknownLanguageError(ValueError):
    """Raised when an explicit language code is not one of the supported ones."""

    def __init__(self, value: str) -> None:
        self.value = value
        super().__init__(f"unsupported language: {value}")
