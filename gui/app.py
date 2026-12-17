"""Tkinter desktop interface for LocalMetaClean.

The GUI is a thin shell around :mod:`core`: it collects paths, calls
``inspect_file`` / ``clean_file`` and renders the localized results. No
metadata logic is implemented here. All visible text comes from the JSON
locale files; the language selector defaults to "Auto (system language)".
Drag and drop is optional and needs the ``tkinterdnd2`` package.
"""

from __future__ import annotations

import os
import sys
import tkinter as tk
import tkinter.font as tkfont
from collections.abc import Sequence
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

from core.api import clean_file, expand_input_paths, inspect_file
from core.i18n import AUTO, LANGUAGE_CHOICES, Translator, load_translator
from core.messages import (
    field_label,
    format_risk_summary,
    localized_error,
    risk_label,
    warning_label,
)
from core.models import CleanResult, Inspection, sort_items_by_risk

try:  # optional dependency: enables dragging files onto the window
    from tkinterdnd2 import DND_FILES, TkinterDnD

    _DND_IMPORTED = True
except Exception:  # pragma: no cover - tkinterdnd2 is optional
    DND_FILES = None
    TkinterDnD = None
    _DND_IMPORTED = False

_RISK_COLORS = {"high": "#b00020", "medium": "#a15c00", "low": "#555555"}
_NOT_INSPECTED = "—"


class App:
    """Main application window. Create one instance per Tk root."""

    def __init__(self, root: tk.Tk, *, language_choice: str = AUTO) -> None:
        self.root = root
        self.language_choice = language_choice if language_choice in LANGUAGE_CHOICES else AUTO
        self.translator: Translator = load_translator(self.language_choice)

        self.files: list[Path] = []
        self.inspections: dict[Path, Inspection] = {}
        self.inspect_errors: dict[Path, BaseException] = {}
        self.current_path: Path | None = None
        self.log_lines: list[str] = []
        self._row_paths: dict[str, Path] = {}
        self._language_choices = list(LANGUAGE_CHOICES)
        self._language_labels: list[str] = []
        self._bold_font: Any = None

        self.dnd_enabled = bool(_DND_IMPORTED and hasattr(root, "drop_target_register"))
        self._build_ui()
        self._register_dnd()

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        translator = self.translator
        root = self.root
        root.title(translator.t("gui.window_title"))

        for child in root.winfo_children():
            child.destroy()
        self._row_paths = {}

        outer = ttk.Frame(root, padding=10)
        outer.pack(fill="both", expand=True)

        # Header: application name, tagline and language selector.
        header = ttk.Frame(outer)
        header.pack(fill="x")
        ttk.Label(header, text=translator.t("app.name"), font=("TkDefaultFont", 16, "bold")).pack(
            side="left"
        )
        ttk.Label(header, text=translator.t("app.tagline")).pack(side="left", padx=(10, 0))

        language_box = ttk.Frame(header)
        language_box.pack(side="right")
        ttk.Label(language_box, text=translator.t("gui.language_label")).pack(
            side="left", padx=(0, 4)
        )
        self._language_labels = [translator.t("gui.language_auto")] + [
            translator.native_name(code) for code in LANGUAGE_CHOICES if code != AUTO
        ]
        current_index = self._language_choices.index(self.language_choice)
        self.language_var = tk.StringVar(value=self._language_labels[current_index])
        self.language_box = ttk.Combobox(
            language_box,
            textvariable=self.language_var,
            values=self._language_labels,
            state="readonly",
            width=22,
        )
        self.language_box.pack(side="left")
        self.language_box.bind("<<ComboboxSelected>>", self._on_language_selected)

        # Privacy statement banner.
        banner = tk.Label(
            outer,
            text=translator.t("privacy.short"),
            bg="#e3f2e5",
            fg="#143d1c",
            padx=10,
            pady=6,
            anchor="w",
            justify="left",
        )
        banner.pack(fill="x", pady=(8, 8))
        banner.bind(
            "<Configure>",
            lambda event, widget=banner: widget.configure(wraplength=max(200, event.width - 24)),
        )

        # Toolbar.
        toolbar = ttk.Frame(outer)
        toolbar.pack(fill="x", pady=(0, 6))
        ttk.Button(
            toolbar, text=translator.t("gui.add_files"), command=self._choose_files
        ).pack(side="left")
        ttk.Button(
            toolbar, text=translator.t("gui.add_folder"), command=self._choose_folder
        ).pack(side="left", padx=(6, 0))
        ttk.Button(
            toolbar, text=translator.t("gui.remove_selected"), command=self._remove_selected
        ).pack(side="left", padx=(6, 0))
        ttk.Button(
            toolbar, text=translator.t("gui.clear_list"), command=self._clear_list
        ).pack(side="left", padx=(6, 0))
        self.clean_button = ttk.Button(
            toolbar, text=translator.t("gui.clean_button"), command=self._clean_all
        )
        self.clean_button.pack(side="right")

        # Main area: file list on the left, metadata table on the right.
        paned = ttk.Panedwindow(outer, orient="horizontal")
        paned.pack(fill="both", expand=True)

        left = ttk.Frame(paned, padding=(0, 0, 6, 0))
        right = ttk.Frame(paned, padding=(6, 0, 0, 0))
        paned.add(left, weight=1)
        paned.add(right, weight=3)

        self.file_list_label = ttk.Label(
            left, text=translator.t("gui.file_list_title", count=len(self.files)),
            font=("TkDefaultFont", 10, "bold"),
        )
        self.file_list_label.pack(anchor="w")

        file_frame = ttk.Frame(left)
        file_frame.pack(fill="both", expand=True)
        self.file_tree = ttk.Treeview(
            file_frame,
            columns=("file", "risk"),
            show="headings",
            selectmode="browse",
            height=12,
        )
        self.file_tree.heading("file", text=translator.t("gui.column_file"))
        self.file_tree.heading("risk", text=translator.t("gui.column_risk"))
        self.file_tree.column("file", width=180, anchor="w", stretch=True)
        self.file_tree.column("risk", width=90, anchor="w", stretch=False)
        file_scroll = ttk.Scrollbar(file_frame, orient="vertical", command=self.file_tree.yview)
        self.file_tree.configure(yscrollcommand=file_scroll.set)
        self.file_tree.pack(side="left", fill="both", expand=True)
        file_scroll.pack(side="right", fill="y")
        self.file_tree.bind("<<TreeviewSelect>>", self._on_file_selected)
        for risk_name, color in _RISK_COLORS.items():
            self.file_tree.tag_configure(risk_name, foreground=color)

        if self.dnd_enabled:
            ttk.Label(left, text=translator.t("gui.drop_hint"), foreground="#666666").pack(
                anchor="w", pady=(4, 0)
            )

        self.metadata_heading = ttk.Label(
            right, text=translator.t("gui.metadata_title"), font=("TkDefaultFont", 10, "bold")
        )
        self.metadata_heading.pack(anchor="w")
        self.meta_hint = ttk.Label(right, text="", foreground="#666666", justify="left")
        self.meta_hint.pack(anchor="w")
        self.meta_hint.bind(
            "<Configure>", lambda event, widget=self.meta_hint: widget.configure(wraplength=max(200, event.width))
        )

        meta_frame = ttk.Frame(right)
        meta_frame.pack(fill="both", expand=True)
        self.meta_tree = ttk.Treeview(
            meta_frame,
            columns=("field", "value", "risk"),
            show="headings",
            selectmode="browse",
            height=14,
        )
        self.meta_tree.heading("field", text=translator.t("gui.column_field"))
        self.meta_tree.heading("value", text=translator.t("gui.column_value"))
        self.meta_tree.heading("risk", text=translator.t("gui.column_risk"))
        self.meta_tree.column("field", width=220, anchor="w", stretch=False)
        self.meta_tree.column("value", width=320, anchor="w", stretch=True)
        self.meta_tree.column("risk", width=80, anchor="center", stretch=False)
        meta_y = ttk.Scrollbar(meta_frame, orient="vertical", command=self.meta_tree.yview)
        meta_x = ttk.Scrollbar(meta_frame, orient="horizontal", command=self.meta_tree.xview)
        self.meta_tree.configure(yscrollcommand=meta_y.set, xscrollcommand=meta_x.set)
        self.meta_tree.grid(row=0, column=0, sticky="nsew")
        meta_y.grid(row=0, column=1, sticky="ns")
        meta_x.grid(row=1, column=0, sticky="ew")
        meta_frame.rowconfigure(0, weight=1)
        meta_frame.columnconfigure(0, weight=1)
        bold_font = tkfont.nametofont("TkDefaultFont").copy()
        bold_font.configure(weight="bold")
        self._bold_font = bold_font
        self.meta_tree.tag_configure("high", foreground=_RISK_COLORS["high"], font=bold_font)
        self.meta_tree.tag_configure("medium", foreground=_RISK_COLORS["medium"])
        self.meta_tree.tag_configure("low", foreground=_RISK_COLORS["low"])

        # Results log.
        log_frame = ttk.Frame(outer)
        log_frame.pack(fill="x", pady=(8, 4))
        ttk.Label(log_frame, text=translator.t("gui.log_title")).pack(anchor="w")
        text_frame = ttk.Frame(log_frame)
        text_frame.pack(fill="x")
        self.log_text = tk.Text(text_frame, height=7, wrap="word", state="disabled")
        log_scroll = ttk.Scrollbar(text_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        log_scroll.pack(side="right", fill="y")
        for line in self.log_lines:
            self.log_text.configure(state="normal")
            self.log_text.insert("end", line + "\n")
            self.log_text.configure(state="disabled")
        if self.log_lines:
            self.log_text.see("end")

        # Status bar.
        self.status_var = tk.StringVar(value=translator.t("gui.status_ready"))
        ttk.Label(
            outer, textvariable=self.status_var, anchor="w", relief="sunken", padding=(6, 2)
        ).pack(fill="x", pady=(4, 0))

        self._refresh_file_list(select=self.current_path)
        self._render_current()

    def _register_dnd(self) -> None:
        if not self.dnd_enabled:
            return
        try:
            self.root.drop_target_register(DND_FILES)  # type: ignore[attr-defined]
            self.root.dnd_bind("<<Drop>>", self._on_drop)  # type: ignore[attr-defined]
        except Exception:  # pragma: no cover - depends on platform Tk
            self.dnd_enabled = False

    # ----------------------------------------------------------- language
    def _on_language_selected(self, _event: Any = None) -> None:
        label = self.language_var.get()
        try:
            index = self._language_labels.index(label)
        except ValueError:
            index = 0
        self.set_language(self._language_choices[index])

    def set_language(self, choice: str) -> None:
        """Switch interface language and rebuild the widgets in place."""
        self.language_choice = choice if choice in LANGUAGE_CHOICES else AUTO
        self.translator = load_translator(self.language_choice)
        # Previously logged lines are in the old language; drop them rather
        # than mixing languages in one window.
        self.log_lines = []
        self._build_ui()

    # ----------------------------------------------------------- file list
    def add_paths(self, raw_paths: Sequence[str | os.PathLike[str]]) -> None:
        """Add files and folders (folders are expanded to supported files)."""
        added = expand_input_paths(raw_paths, recursive=True)
        if not added:
            self._append_log(self.translator.t("cli.no_files"))
            return
        known = set(self.files)
        new_paths = [path for path in added if path not in known]
        if not new_paths:
            return
        self.files.extend(new_paths)
        self._refresh_file_list(select=self.current_path or new_paths[0])
        if self.current_path is None:
            self.current_path = new_paths[0]
        self._inspect_path(self.current_path)

    def _refresh_file_list(self, select: Path | None = None) -> None:
        translator = self.translator
        self._row_paths = {}
        for item_id in self.file_tree.get_children():
            self.file_tree.delete(item_id)
        for index, path in enumerate(self.files):
            row_id = f"row{index}"
            self._row_paths[row_id] = path
            tags: tuple[str, ...] = ()
            inspection = self.inspections.get(path)
            if inspection is not None:
                highest = inspection.summary.highest
                if highest is None:
                    risk_text = translator.t("risk.none")
                else:
                    risk_text = risk_label(translator, highest)
                    tags = (highest.value,)
            elif path in self.inspect_errors:
                risk_text = translator.t("gui.cell_error")
                tags = ("high",)
            else:
                risk_text = _NOT_INSPECTED
            self.file_tree.insert(
                "", "end", iid=row_id, values=(path.name, risk_text), tags=tags
            )
        self.file_list_label.configure(
            text=translator.t("gui.file_list_title", count=len(self.files))
        )
        if select is not None and select in self._row_paths.values():
            for row_id, path in self._row_paths.items():
                if path == select:
                    self.file_tree.selection_set(row_id)
                    self.file_tree.focus(row_id)
                    self.file_tree.see(row_id)
                    break

    def _on_file_selected(self, _event: Any = None) -> None:
        selection = self.file_tree.selection()
        if not selection:
            return
        path = self._row_paths.get(selection[0])
        if path is None:
            return
        already_inspected = path in self.inspections or path in self.inspect_errors
        if path == self.current_path and already_inspected:
            return
        self.current_path = path
        self._inspect_path(path)

    def _remove_selected(self) -> None:
        selection = self.file_tree.selection()
        paths = [self._row_paths[row] for row in selection if row in self._row_paths]
        if not paths:
            return
        for path in paths:
            if path in self.files:
                self.files.remove(path)
            self.inspections.pop(path, None)
            self.inspect_errors.pop(path, None)
        if self.current_path in paths:
            self.current_path = self.files[0] if self.files else None
        self._refresh_file_list(select=self.current_path)
        if self.current_path is not None:
            self._inspect_path(self.current_path)
        else:
            self._render_current()

    def _clear_list(self) -> None:
        self.files.clear()
        self.inspections.clear()
        self.inspect_errors.clear()
        self.current_path = None
        self._refresh_file_list()
        self._render_current()

    # ------------------------------------------------------------ dialogs
    def _choose_files(self) -> None:
        translator = self.translator
        chosen = filedialog.askopenfilenames(
            parent=self.root,
            title=translator.t("gui.file_dialog_title"),
            filetypes=[
                (
                    translator.t("gui.filetypes_supported"),
                    ("*.jpg", "*.jpeg", "*.png", "*.webp", "*.pdf"),
                ),
                (translator.t("gui.filetypes_all"), ("*.*", "*")),
            ],
        )
        if chosen:
            self.add_paths(list(chosen))

    def _choose_folder(self) -> None:
        translator = self.translator
        folder = filedialog.askdirectory(
            parent=self.root, title=translator.t("gui.folder_dialog_title")
        )
        if folder:
            self.add_paths([folder])

    def _on_drop(self, event: Any) -> Any:
        try:
            raw_paths = list(self.root.tk.splitlist(event.data))  # type: ignore[attr-defined]
        except Exception:
            raw_paths = [getattr(event, "data", "")]
        self.add_paths(raw_paths)
        return getattr(event, "action", None)

    # ---------------------------------------------------------- inspection
    def _inspect_path(self, path: Path, *, force: bool = False) -> None:
        translator = self.translator
        if not force and (path in self.inspections or path in self.inspect_errors):
            self._render_current()
            return
        self.status_var.set(translator.t("gui.status_inspecting", path=str(path)))
        self.root.configure(cursor="watch")
        self.root.update_idletasks()
        try:
            inspection = inspect_file(path)
        except Exception as error:  # noqa: BLE001 - shown as a localized message
            self.inspect_errors[path] = error
            self.inspections.pop(path, None)
            self._append_log(
                translator.t(
                    "gui.inspect_failed", path=str(path), message=localized_error(translator, error)
                )
            )
        else:
            self.inspections[path] = inspection
            self.inspect_errors.pop(path, None)
        finally:
            self.root.configure(cursor="")
        self._refresh_file_list(select=path)
        self._render_current()
        self.status_var.set(translator.t("gui.status_ready"))

    def _render_current(self) -> None:
        translator = self.translator
        if not hasattr(self, "meta_tree"):
            return
        for item_id in self.meta_tree.get_children():
            self.meta_tree.delete(item_id)
        path = self.current_path
        if path is None:
            self.metadata_heading.configure(text=translator.t("gui.metadata_title"))
            prompt = (
                translator.t("gui.select_file_prompt")
                if self.files
                else translator.t("gui.no_file_prompt")
            )
            self.meta_hint.configure(text=prompt)
            return
        if path in self.inspect_errors:
            self.metadata_heading.configure(text=path.name)
            self.meta_hint.configure(text=localized_error(translator, self.inspect_errors[path]))
            return
        inspection = self.inspections.get(path)
        if inspection is None:
            self.metadata_heading.configure(text=path.name)
            self.meta_hint.configure(text="")
            return
        self.metadata_heading.configure(
            text=translator.t(
                "gui.metadata_heading",
                name=path.name,
                summary=format_risk_summary(translator, inspection.summary),
            )
        )
        self.meta_hint.configure(text="")
        for item in sort_items_by_risk(inspection.items):
            self.meta_tree.insert(
                "",
                "end",
                values=(
                    field_label(translator, item.key),
                    item.value,
                    risk_label(translator, item.risk),
                ),
                tags=(item.risk.value,),
            )

    # ------------------------------------------------------------ cleaning
    def clean_paths(
        self, paths: Sequence[Path], output_dir: str | os.PathLike[str]
    ) -> list[CleanResult | BaseException]:
        """Clean each path into *output_dir*. No dialogs; shared with tests."""
        translator = self.translator
        results: list[CleanResult | BaseException] = []
        total = len(paths)
        for index, path in enumerate(paths, start=1):
            self.status_var.set(
                translator.t(
                    "gui.status_cleaning", name=path.name, index=index, total=total
                )
            )
            self.root.configure(cursor="watch")
            self.root.update_idletasks()
            try:
                result = clean_file(path, output_dir)
            except Exception as error:  # noqa: BLE001 - shown as a localized message
                results.append(error)
                self._append_log(
                    translator.t(
                        "gui.clean_failed",
                        path=str(path),
                        message=localized_error(translator, error),
                    )
                )
                continue
            finally:
                self.root.configure(cursor="")
            results.append(result)
            self._append_clean_result(result)
        return results

    def _append_clean_result(self, result: CleanResult) -> None:
        translator = self.translator
        self._append_log(
            translator.t(
                "gui.result_line",
                source=str(result.source),
                output=str(result.output),
                removed=result.removed_count,
                retained=result.remaining_count,
            )
        )
        if result.removed:
            labels = ", ".join(
                field_label(translator, item.key) for item in sort_items_by_risk(result.removed)
            )
            self._append_log(translator.t("gui.removed_list", fields=labels))
        if result.remaining:
            labels = ", ".join(
                field_label(translator, item.key) for item in sort_items_by_risk(result.remaining)
            )
            self._append_log(translator.t("gui.retained_list", fields=labels))
        for code in result.warnings:
            self._append_log(
                translator.t("gui.warning_line", message=warning_label(translator, code))
            )

    def _append_log(self, text: str) -> None:
        self.log_lines.append(text)
        if not hasattr(self, "log_text"):
            return
        self.log_text.configure(state="normal")
        self.log_text.insert("end", text + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _clean_all(self) -> None:
        translator = self.translator
        if not self.files:
            messagebox.showinfo(
                translator.t("app.name"),
                translator.t("gui.no_files_to_clean"),
                parent=self.root,
            )
            return
        initial = self.current_path.parent if self.current_path else Path.home()
        directory = filedialog.askdirectory(
            parent=self.root,
            title=translator.t("gui.choose_output_title"),
            initialdir=str(initial),
        )
        if not directory:
            return
        results = self.clean_paths(list(self.files), directory)
        succeeded = sum(1 for result in results if isinstance(result, CleanResult))
        failed = len(results) - succeeded
        self.status_var.set(translator.t("gui.status_done"))
        messagebox.showinfo(
            translator.t("gui.summary_title"),
            translator.t(
                "gui.summary_body",
                count=len(results),
                succeeded=succeeded,
                failed=failed,
                output=directory,
            ),
            parent=self.root,
        )


def _create_root() -> tk.Tk:
    if _DND_IMPORTED and TkinterDnD is not None:
        try:
            return TkinterDnD.Tk()
        except Exception:  # pragma: no cover - fall back when tkdnd is unavailable
            pass
    return tk.Tk()


def main() -> int:
    """Launch the desktop application."""
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = _create_root()
    root.geometry("1040x740")
    root.minsize(880, 620)
    App(root)
    root.mainloop()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
