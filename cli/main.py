"""Command-line entry point for LocalMetaClean.

Usage::

    python -m cli.main inspect photo.jpg --lang auto
    python -m cli.main clean photo.jpg document.pdf -o cleaned --lang zh-Hant

The CLI only orchestrates :mod:`core` and formats localized output. All
metadata handling lives in the core package.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from core import __version__
from core.api import clean_file, expand_input_paths, inspect_file
from core.errors import LocaleDataError, MetaCleanError, UnknownLanguageError
from core.i18n import (
    AUTO,
    LANGUAGE_CHOICES,
    Translator,
    load_translator,
)
from core.messages import (
    format_risk_summary,
    item_label,
    localized_error,
    risk_label,
    warning_label,
)
from core.models import CleanResult, Inspection, MetadataItem, sort_items_by_risk

EXIT_OK = 0
EXIT_FAILURE = 1
EXIT_USAGE = 2

_ANSI_COLORS = {"high": "\033[31m", "medium": "\033[33m"}
_ANSI_RESET = "\033[0m"
_CHOICES_TEXT = ", ".join(LANGUAGE_CHOICES)


class _Painter:
    """Optional ANSI colouring for risk lines (only on colour terminals)."""

    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def line(self, text: str, item: MetadataItem) -> str:
        if not self.enabled:
            return text
        color = _ANSI_COLORS.get(item.risk.value)
        if not color:
            return text
        return f"{color}{text}{_ANSI_RESET}"


def _configure_stdio() -> None:
    """Make redirected output UTF-8 so localized text never crashes."""
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream.isatty():
                stream.reconfigure(errors="replace")  # type: ignore[union-attr]
            else:
                stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError, OSError):
            continue


def _color_enabled(stream: Any, no_color: bool) -> bool:
    if no_color or os.environ.get("NO_COLOR"):
        return False
    try:
        if not stream.isatty():
            return False
    except (AttributeError, ValueError, OSError):
        return False
    if os.name == "nt":
        # Classic cmd.exe consoles do not interpret ANSI escapes by default.
        return bool(os.environ.get("WT_SESSION") or os.environ.get("TERM"))
    return True


def _prescan_lang(argv: Sequence[str]) -> str | None:
    value: str | None = None
    index = 0
    while index < len(argv):
        argument = argv[index]
        if argument == "--lang" and index + 1 < len(argv):
            value = argv[index + 1]
            index += 2
            continue
        if argument.startswith("--lang="):
            value = argument.split("=", 1)[1]
        index += 1
    return value


def build_parser(translator: Translator) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="localmetaclean",
        description=translator.t("cli.description"),
        epilog=translator.t("privacy.detailed"),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        add_help=False,
    )
    parser.add_argument(
        "-h", "--help", action="help", help=translator.t("cli.help_help")
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
        help=translator.t("cli.version_help"),
    )
    parser.add_argument(
        "--lang",
        choices=list(LANGUAGE_CHOICES),
        default=argparse.SUPPRESS,
        help=translator.t("cli.lang_help"),
    )

    subparsers = parser.add_subparsers(dest="command", required=True, metavar="{inspect,clean}")

    def add_common(sub: argparse.ArgumentParser) -> None:
        sub.add_argument(
            "-h", "--help", action="help", help=translator.t("cli.help_help")
        )
        sub.add_argument(
            "--lang",
            choices=list(LANGUAGE_CHOICES),
            default=argparse.SUPPRESS,
            help=translator.t("cli.lang_help"),
        )
        sub.add_argument("--json", action="store_true", help=translator.t("cli.json_help"))
        sub.add_argument(
            "--recursive", action="store_true", help=translator.t("cli.recursive_help")
        )
        sub.add_argument(
            "--no-color", action="store_true", help=translator.t("cli.no_color_help")
        )
        sub.add_argument("paths", nargs="+", help=translator.t("cli.paths_help"))

    inspect_parser = subparsers.add_parser(
        "inspect",
        help=translator.t("cli.inspect_help"),
        description=translator.t("cli.inspect_description"),
        epilog=translator.t("privacy.detailed"),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        add_help=False,
    )
    add_common(inspect_parser)

    clean_parser = subparsers.add_parser(
        "clean",
        help=translator.t("cli.clean_help"),
        description=translator.t("cli.clean_description"),
        epilog=translator.t("privacy.detailed"),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        add_help=False,
    )
    clean_parser.add_argument(
        "-o",
        "--output-dir",
        required=True,
        help=translator.t("cli.output_dir_help"),
    )
    clean_parser.add_argument(
        "--overwrite", action="store_true", help=translator.t("cli.overwrite_help")
    )
    add_common(clean_parser)
    return parser


def _error_dict(error: BaseException) -> dict[str, Any]:
    if isinstance(error, MetaCleanError):
        return {"code": error.code, "detail": error.detail}
    return {"code": "processing_failed", "detail": f"{type(error).__name__}: {error}"}


def _envelope(command: str, translator: Translator, results: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "tool": "LocalMetaClean",
        "version": __version__,
        "language": translator.language,
        "command": command,
        "results": results,
    }


def _print_json(payload: dict[str, Any]) -> None:
    try:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    except UnicodeEncodeError:
        print(json.dumps(payload, ensure_ascii=True, indent=2))


def _field_line(translator: Translator, item: MetadataItem, painter: _Painter) -> str:
    line = translator.t(
        "cli.field_line",
        risk=risk_label(translator, item.risk),
        field=item_label(translator, item),
        value=item.value,
    )
    return painter.line(line, item)


def _print_inspection(translator: Translator, inspection: Inspection, painter: _Painter) -> None:
    print(translator.t("cli.file_header", path=str(inspection.path)))
    if inspection.kind == "image":
        print(translator.t("cli.type_image", format=inspection.format))
    else:
        print(translator.t("cli.type_pdf"))
    if inspection.items:
        print(format_risk_summary(translator, inspection.summary))
        for item in sort_items_by_risk(inspection.items):
            print(_field_line(translator, item, painter))
    else:
        print(translator.t("risk.summary_none"))


def _print_clean_result(translator: Translator, result: CleanResult, painter: _Painter) -> None:
    _print_inspection(translator, result.before, painter)
    print(translator.t("cli.saved_to", path=str(result.output)))
    print(translator.t("cli.source_unchanged", path=str(result.source)))
    print(translator.t("cli.removed_count", count=result.removed_count))
    print(translator.t("cli.retained_count", count=result.remaining_count))
    for item in sort_items_by_risk(result.remaining):
        print(_field_line(translator, item, painter))
    if result.warnings:
        print(translator.t("cli.warnings_header"))
        for code in result.warnings:
            print(translator.t("cli.warning_line", message=warning_label(translator, code)))


def _run_inspect(args: argparse.Namespace, translator: Translator) -> int:
    files = expand_input_paths(args.paths, recursive=args.recursive)
    if not files:
        if args.json:
            _print_json(_envelope("inspect", translator, []))
        else:
            print(translator.t("cli.no_files"), file=sys.stderr)
        return EXIT_FAILURE

    painter = _Painter(_color_enabled(sys.stdout, args.no_color) and not args.json)
    results: list[dict[str, Any]] = []
    failures = 0
    for path in files:
        try:
            inspection = inspect_file(path)
        except Exception as error:  # noqa: BLE001 - every failure becomes a user message
            failures += 1
            if args.json:
                results.append({"path": str(path), "ok": False, "error": _error_dict(error)})
            else:
                print(
                    translator.t("cli.error_line", message=localized_error(translator, error)),
                    file=sys.stderr,
                )
            continue
        if args.json:
            results.append({"ok": True, **inspection.to_dict()})
        else:
            _print_inspection(translator, inspection, painter)
            print()

    if args.json:
        _print_json(_envelope("inspect", translator, results))
    else:
        print(translator.t("cli.inspect_done", count=len(files) - failures, failed=failures))
    return EXIT_OK if failures == 0 else EXIT_FAILURE


def _run_clean(args: argparse.Namespace, translator: Translator) -> int:
    files = expand_input_paths(args.paths, recursive=args.recursive)
    if not files:
        if args.json:
            _print_json(_envelope("clean", translator, []))
        else:
            print(translator.t("cli.no_files"), file=sys.stderr)
        return EXIT_FAILURE

    output_dir = Path(args.output_dir)
    painter = _Painter(_color_enabled(sys.stdout, args.no_color) and not args.json)
    results: list[dict[str, Any]] = []
    failures = 0
    for path in files:
        try:
            result = clean_file(path, output_dir, overwrite=args.overwrite)
        except Exception as error:  # noqa: BLE001 - every failure becomes a user message
            failures += 1
            if args.json:
                results.append({"path": str(path), "ok": False, "error": _error_dict(error)})
            else:
                print(
                    translator.t("cli.error_line", message=localized_error(translator, error)),
                    file=sys.stderr,
                )
            continue
        if args.json:
            results.append({"ok": True, **result.to_dict()})
        else:
            _print_clean_result(translator, result, painter)
            print()

    if args.json:
        _print_json(_envelope("clean", translator, results))
    else:
        print(translator.t("cli.clean_done", count=len(files) - failures, failed=failures))
    return EXIT_OK if failures == 0 else EXIT_FAILURE


def main(argv: Sequence[str] | None = None) -> int:
    argument_list = list(sys.argv[1:] if argv is None else argv)
    _configure_stdio()

    requested = _prescan_lang(argument_list)
    try:
        translator = load_translator(requested or AUTO)
    except UnknownLanguageError:
        try:
            fallback = load_translator(AUTO)
            message = fallback.t("cli.invalid_lang", value=requested, choices=_CHOICES_TEXT)
        except MetaCleanError:
            message = f"unsupported language: {requested}"
        print(message, file=sys.stderr)
        return EXIT_USAGE
    except LocaleDataError as error:
        print(f"LocalMetaClean: {error}", file=sys.stderr)
        return EXIT_FAILURE

    parser = build_parser(translator)
    args = parser.parse_args(argument_list)

    if args.command == "inspect":
        return _run_inspect(args, translator)
    if args.command == "clean":
        return _run_clean(args, translator)
    return EXIT_USAGE  # pragma: no cover - argparse requires a subcommand


if __name__ == "__main__":
    raise SystemExit(main())
