"""Guards for the "no network, no telemetry" promise."""

from __future__ import annotations

import ast
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

APPLICATION_PATHS = (
    PROJECT_ROOT / "core",
    PROJECT_ROOT / "cli",
    PROJECT_ROOT / "gui",
    PROJECT_ROOT / "localmetaclean_gui.py",
)

FORBIDDEN_MODULES = frozenset(
    {
        "aiohttp",
        "asyncio",
        "ftplib",
        "http",
        "httplib",
        "httpx",
        "imaplib",
        "paramiko",
        "poplib",
        "requests",
        "smtplib",
        "socket",
        "socketserver",
        "ssl",
        "telnetlib",
        "urllib",
        "urllib2",
        "urllib3",
        "webbrowser",
        "websocket",
        "websockets",
        "xmlrpc",
    }
)

FORBIDDEN_URL_PREFIXES = ("http://", "https://", "ftp://", "ws://", "wss://")


def _application_files() -> list[Path]:
    files: list[Path] = []
    for target in APPLICATION_PATHS:
        if target.is_dir():
            files.extend(sorted(target.rglob("*.py")))
        elif target.is_file():
            files.append(target)
    return files


def test_application_files_exist() -> None:
    assert len(_application_files()) >= 8


def test_no_network_modules_are_imported() -> None:
    offenders: list[str] = []
    for path in _application_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".", 1)[0]
                    if root in FORBIDDEN_MODULES:
                        offenders.append(f"{path.name}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                root = node.module.split(".", 1)[0]
                if root in FORBIDDEN_MODULES:
                    offenders.append(f"{path.name}: from {node.module} import ...")
    assert offenders == []


def test_no_network_urls_in_application_code() -> None:
    offenders: list[str] = []
    for path in _application_files():
        text = path.read_text(encoding="utf-8")
        for prefix in FORBIDDEN_URL_PREFIXES:
            if prefix in text:
                offenders.append(f"{path.name}: {prefix}")
    assert offenders == []


def test_no_telemetry_or_upload_helpers() -> None:
    suspicious = ("upload_file", "send_analytics", "track_event", "telemetry_enabled")
    offenders: list[str] = []
    for path in _application_files():
        text = path.read_text(encoding="utf-8")
        for token in suspicious:
            if token in text:
                offenders.append(f"{path.name}: {token}")
    assert offenders == []
