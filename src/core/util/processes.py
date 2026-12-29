"""Launch background helpers without opening or inheriting a terminal."""

import subprocess
import sys


def background_process_kwargs() -> dict:
    """Keep helpers noninteractive and leave GUI windows unaffected."""
    kwargs = {"stdin": subprocess.DEVNULL}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    else:
        kwargs["start_new_session"] = True
    return kwargs
