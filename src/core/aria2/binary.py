"""Locate the aria2c executable this app should launch.

Per the task brief: the `aria2c` wheel (lib-repos/aria2-wheel, imported as
the `aria2c` package -- see its src/aria2c/__init__.py) bundles a static
aria2c binary under `<package dir>/bin/aria2c[.exe]`. We must find that path
*independent of where the venv/site-packages happen to live* (dev machine,
CI, another user's install), and independent of whether we're running from
source or from a frozen Nuitka build where the venv doesn't exist at all.

Two supported strategies (see README "aria2 bridge" section for the
rationale), tried in this order:

1. **Frozen build**: build.py's Nuitka packaging step copies the resolved
   binary next to the built executable (see build.py / tasks.py `compile`
   step) as ``<exe dir>/aria2/aria2c[.exe]``. This is what ships to users, so
   check it first -- it works with zero Python import and no dependency on
   the aria2c wheel being present at runtime at all.
2. **Dev / source run**: ``import aria2c`` (the aria2-wheel package) and use
   its own ``ARIA2C`` constant, which is computed from that package's own
   ``__file__`` at import time -- so it's correct no matter where pip put it.

If neither yields an existing file, we fall back to searching ``PATH`` (a
system-installed aria2c, e.g. from a Linux distro package), and finally let
the user point at a binary explicitly via Settings -> General -> aria2c path.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from typing import Optional

from core.util.functions import is_frozen


def _frozen_bundled_binary() -> Optional[Path]:
    if not is_frozen():
        return None
    exe_dir = Path(sys.argv[0]).resolve().parent
    name = "aria2c.exe" if sys.platform == "win32" else "aria2c"
    candidate = exe_dir / "aria2" / name
    if candidate.is_file():
        return candidate
    # also accept it sitting directly next to the executable
    candidate = exe_dir / name
    if candidate.is_file():
        return candidate
    return None


def _wheel_package_binary() -> Optional[Path]:
    try:
        import aria2c  # the aria2-wheel package
    except ImportError:
        return None
    path = getattr(aria2c, "ARIA2C", None)
    if path is None:
        return None
    path = Path(path)
    return path if path.is_file() else None


def _path_binary() -> Optional[Path]:
    name = "aria2c.exe" if sys.platform == "win32" else "aria2c"
    found = shutil.which(name)
    return Path(found) if found else None


def find_aria2c(explicit_path: Optional[str] = None) -> Optional[Path]:
    """Resolve the aria2c binary to launch.

    Parameters:
        explicit_path: a user-configured override (Settings -> General),
            checked first and returned as-is (even if it doesn't currently
            exist) so the caller can surface a precise "file not found"
            error instead of silently falling back to a different binary.

    Returns:
        The resolved Path, or None if no strategy found a binary.
    """
    if explicit_path:
        return Path(explicit_path)

    for strategy in (_frozen_bundled_binary, _wheel_package_binary, _path_binary):
        found = strategy()
        if found is not None:
            return found
    return None


def bundle_destination_for_build(build_output_dir: Path) -> Path:
    """Where build.py should copy the resolved aria2c binary during
    packaging, so `_frozen_bundled_binary()` finds it at runtime.

    Kept here (rather than duplicated in build.py) so the "where does the
    frozen app look for aria2c" answer has exactly one source of truth.
    """
    name = "aria2c.exe" if sys.platform == "win32" else "aria2c"
    return build_output_dir / "aria2" / name
