import sys
import json
import subprocess
from pathlib import Path

# Import first: installs a passthrough `_()` into builtins so every module
# that calls _("...") -- including at import time -- has it available before
# the real language catalog is loaded below.
from core.util.i18n import install_language

import wx
from app_info import APP_NAME, APP_VERSION
from core.util.functions import is_frozen
from core.config.settings import Settings
from core.config.key_config import KeyConfig
from core.util.processes import background_process_kwargs


class GoliathApp(wx.App):
    def __init__(self, smoke_result=None):
        self.smoke_result = smoke_result
        self.smoke_passed = False
        super().__init__(redirect=False)

    def OnInit(self):
        self.SetAppName(APP_NAME)
        settings = Settings.get_instance()
        install_language(settings.get("general", "language", "system"))

        # Imported here, not at module load time: every gui.* module (menus,
        # dialogs, panels) builds its user-facing strings -- some at import
        # time -- via _(). Deferring the import until after
        # install_language() runs means those strings pick up the real
        # saved language instead of always freezing to English/identity at
        # process start.
        from gui.main_window import MainWindow

        KeyConfig.get_instance()

        frame = MainWindow(smoke_test=self.smoke_result is not None)
        self.SetTopWindow(frame)

        frame.Show()
        if self.smoke_result is not None:
            wx.CallAfter(self._smoke_test, frame)
            return True
        if settings.get("general", "start_minimized_to_tray", False):
            frame._hide_to_tray()
        if is_frozen() and settings.get("general", "auto_check_for_updates", True):
            wx.CallAfter(frame.check_for_updates, True)

        return True

    def _smoke_test(self, frame):
        from core.aria2.binary import find_aria2c
        from core.util.i18n import get_lang_dir
        from gui.dialogs.key_config_dialog import KeyConfigDialog
        from gui.shell.shortcuts import parse_shortcut
        from gui.shell.menu_bar import ID_ADD_DOWNLOAD
        from core.updates import UpdateClient
        report = {"passed": False, "version": APP_VERSION, "frozen": is_frozen()}
        try:
            binary = find_aria2c()
            if binary is None:
                raise RuntimeError("The bundled aria2 daemon is missing.")
            version = subprocess.run([str(binary), "--version"], capture_output=True,
                                     text=True, check=True, timeout=20,
                                     **background_process_kwargs()).stdout
            report["aria2"] = version.splitlines()[0]
            if not (get_lang_dir() / "fr/LC_MESSAGES/GoliathDomain.mo").is_file():
                raise RuntimeError("The packaged translation catalog is missing.")
            with KeyConfigDialog(frame, frame._menu_bar.shortcut_actions,
                                 frame._menu_bar.refresh_shortcuts):
                pass
            if frame._menu_bar.bindings[parse_shortcut("Ctrl+N")] != ID_ADD_DOWNLOAD:
                raise RuntimeError("The shortcut manager is not bound to commands.")
            if frame._tray:
                frame._hide_to_tray()
                if frame.IsShown():
                    raise RuntimeError("Hide to tray failed.")
                frame._tray._on_show(None)
                if not frame.IsShown():
                    raise RuntimeError("Restore from tray failed.")
            UpdateClient()
            self.smoke_passed = report["passed"] = True
        except Exception as error:
            report["error"] = repr(error)
        finally:
            self.smoke_result.write_text(json.dumps(report), encoding="utf-8")
            if frame._tray:
                frame._tray.RemoveIcon()
                frame._tray.Destroy()
                frame._tray = None
            frame._api.stop(timeout=1)
            frame.Destroy()

    def OnExit(self):
        from core.config.db import close_connection
        close_connection()
        return 0


def main():
    smoke_result = Path(sys.argv[2]) if len(sys.argv) == 3 and sys.argv[1] == "--self-test" else None
    app = GoliathApp(smoke_result)
    app.MainLoop()
    return int(smoke_result is not None and not app.smoke_passed)


if __name__ == "__main__":
    sys.exit(main())
