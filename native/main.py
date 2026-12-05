"""© 2026 Peter Meurer – GNU GPL v3
PotteryDrawer – native Fassung.  Start:  python native/main.py [projekt.potterydrawer.json]"""
from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)


def main(argv: list | None = None) -> int:
    from PySide6.QtWidgets import QApplication
    from scherben import i18n
    from scherben.mainwindow import MainWindow, apply_look

    argv = list(sys.argv if argv is None else argv)
    app = QApplication.instance() or QApplication(argv)
    app.setOrganizationName('PotteryDrawer')
    app.setApplicationName('PotteryDrawer')
    app.setApplicationDisplayName('')
    i18n.init_ui_lang()                  # QSettings 'lang', sonst Systemsprache, sonst Deutsch
    apply_look(app)
    win = MainWindow()
    win.show()
    if len(argv) > 1 and os.path.isfile(argv[1]):
        win.open_path(argv[1])
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
