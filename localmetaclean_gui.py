"""Entry point used for the frozen (PyInstaller) Windows build.

Run from a source checkout with ``python localmetaclean_gui.py`` or
``python -m gui.app``.
"""

from gui.app import main

if __name__ == "__main__":
    raise SystemExit(main())
