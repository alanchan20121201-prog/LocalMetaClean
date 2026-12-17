# LocalMetaClean — PyInstaller spec
#
# Build from the repository root:
#     pyinstaller --noconfirm --clean packaging\LocalMetaClean.spec
#
# The result is a single self-contained executable:
#     dist\LocalMetaClean.exe      (Windows)
#     dist\LocalMetaClean          (Linux/macOS, useful only for local checks)
#
# The official release build runs on windows-latest; see
# .github/workflows/release.yml.

from importlib.util import find_spec
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

project_root = Path(SPECPATH).resolve().parent  # noqa: F821 - provided by PyInstaller

# Locale catalogs are loaded at runtime from ``locales/`` next to the bundled
# application (sys._MEIPASS); see core/i18n.py.
datas = [(str(project_root / "locales"), "locales")]
binaries = []
hiddenimports = [
    "tkinter",
    "tkinter.font",
    "tkinter.filedialog",
    "tkinter.messagebox",
    "tkinter.ttk",
]

# Drag and drop is optional. Bundle tkinterdnd2 (including its tkdnd native
# libraries) only when the build environment has it installed.
if find_spec("tkinterdnd2") is not None:
    dnd_datas, dnd_binaries, dnd_hiddenimports = collect_all("tkinterdnd2")
    datas += dnd_datas
    binaries += dnd_binaries
    hiddenimports += dnd_hiddenimports

a = Analysis(
    [str(project_root / "localmetaclean_gui.py")],
    pathex=[str(project_root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "ruff"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="LocalMetaClean",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version=str(project_root / "packaging" / "version_info.txt"),
)
