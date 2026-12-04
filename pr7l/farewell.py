"""PR7-L's farewell (0.10.0, its last release): PR7-L is now the TAGS section of PR7-H, so at start PR7-L says so and
offers the way over. The family update brings this release to every PR7-L; nothing else in PR7-L changes.

    PR7-H 0.8+ installed   OPEN PR7-H (these files, in TAGS) / UNINSTALL PR7-L (PR7-H opens, then PR7-L's own
                           uninstaller) / KEEP USING PR7-L
    PR7-H older or absent  GET PR7-H (its latest release) / KEEP USING PR7-L: no uninstall offered, so nobody is left
                           without a tag editor (PR7-H 0.7 had no TAGS)

PR7-H takes PR7-L's settings (HKCU\\Software\\Paragon\\PR7-L) on its first start; PR7-L's uninstaller leaves them, so
the order doesn't matter. `FarewellDialog` is the window; `run(paths, ask=...)` takes a stand-in in tests."""

from __future__ import annotations

import subprocess
import sys

from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from . import family, settings
from .updates import version_tuple

PR7H = "PR7-H"
PR7H_WITH_TAGS = "0.8.0"
PR7H_RELEASES = "https://github.com/ARYEZ/Paragon-PR7-H/releases/latest"
DISMISSED = "farewell_dismissed"


def pr7h_version(reader=None) -> str:
    """The installed PR7-H's version from its uninstall entry ("" if it isn't installed); Linux: its launcher."""
    if sys.platform != "win32" and reader is None:
        return PR7H_WITH_TAGS if family.find(PR7H) else ""
    reader = reader or family._read_registry
    entry = reader("HKCU", family.UNINSTALL.format(family.APPS[PR7H])) or {}
    return entry.get("DisplayVersion", "") if (entry.get("InstallLocation") or entry.get("DisplayVersion")) else ""


def pr7h_state(reader=None) -> str:
    """'ready' (PR7-H with TAGS), 'old' (PR7-H before 0.8) or 'missing'."""
    v = pr7h_version(reader)
    if not v:
        return "missing"
    return "ready" if version_tuple(v) >= version_tuple(PR7H_WITH_TAGS) else "old"


def uninstall_command(reader=None) -> list[str] | None:
    """PR7-L's own uninstaller (unins000.exe, from its uninstall entry), or None (not installed by the installer)."""
    if sys.platform != "win32" and reader is None:
        return None
    reader = reader or family._read_registry
    entry = reader("HKCU", family.UNINSTALL.format(family.APPS["PR7-L"])) or {}
    cmd = (entry.get("UninstallString") or "").strip()
    if not cmd:
        return None
    return [cmd.strip('"')]


def should_show() -> bool:
    return not settings.get_bool(DISMISSED, False)


def text(state: str) -> tuple[str, str]:
    """(heading, body) for the dialog."""
    heading = "PR7-L IS NOW PART OF PR7-H"
    common = ("Everything PR7-L does (the tag panel, covers, MusicBrainz, Discogs, converters, actions, export, the "
              "filter) is now the TAGS section of PR7-H, the family's renamer and media manager. PR7-L won't get "
              "further updates.")
    if state == "ready":
        body = (common + "\n\nPR7-H is installed. The first time it starts it brings over your saved actions, "
                "export templates, options, open folders and Discogs token. Explorer's \"Tag with PR7-H\" replaces "
                "\"PR7-L\".")
    elif state == "old":
        body = (common + "\n\nYour PR7-H is older than 0.8, which has TAGS. Update it (PR7-H: Help > Check for "
                "Updates, or PR7-U), then come back here to uninstall PR7-L.")
    else:
        body = (common + "\n\nGet PR7-H (free, like PR7-L). Its first start brings over your saved actions, export "
                "templates, options, open folders and Discogs token. Then PR7-L can be uninstalled.")
    return heading, body


def open_pr7h(paths: list[str]) -> bool:
    """PR7-H with these files and folders in TAGS (its --tags), or PR7-H on TAGS when there are none."""
    return family.launch(PR7H, ["--tags", *paths])


def uninstall(reader=None, popen=subprocess.Popen) -> bool:
    """Start PR7-L's uninstaller and let PR7-L close: Inno's uninstaller asks "Are you sure", and by then PR7-L has
    gone, so its files can be removed."""
    cmd = uninstall_command(reader)
    if not cmd:
        return False
    popen(cmd, close_fds=True)
    return True


# ------------------------------------------------------------------------------------------------ the window
def run(paths: list[str], parent=None, ask=None) -> str:
    """Show the farewell (unless dismissed) and act on the choice. Returns 'keep' (PR7-L carries on) or 'quit'
    (PR7-H was opened / the uninstaller started: PR7-L exits). `ask(state)` replaces the dialog in tests."""
    if not should_show():
        return "keep"
    state = pr7h_state()
    if ask is not None:
        choice, dismiss = ask(state)
    else:
        dlg = FarewellDialog(state, parent)
        dlg.exec()
        choice, dismiss = dlg.choice, dlg.dismiss.isChecked()
    if dismiss:
        settings.set(DISMISSED, True)
    if choice == "open" and open_pr7h(paths):
        return "quit"
    if choice == "uninstall":
        open_pr7h(paths)
        return "quit" if uninstall() else "keep"
    if choice == "get":
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl(PR7H_RELEASES))
    return "keep"


class FarewellDialog(QDialog):
    def __init__(self, state: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Paragon PR7-L")
        self.choice = "keep"
        heading, body = text(state)
        col = QVBoxLayout(self)
        col.setContentsMargins(24, 22, 24, 18)
        col.setSpacing(14)
        title = QLabel(heading)
        title.setProperty("role", "heading")
        col.addWidget(title)
        msg = QLabel(body)
        msg.setWordWrap(True)
        msg.setMinimumWidth(460)
        col.addWidget(msg)
        self.dismiss = QCheckBox("Don't show this again")
        col.addWidget(self.dismiss)
        row = QHBoxLayout()
        row.addStretch(1)
        self.buttons = {}
        choices = ([("open", "OPEN PR7-H"), ("uninstall", "UNINSTALL PR7-L")] if state == "ready"
                   else [("get", "GET PR7-H")]) + [("keep", "KEEP USING PR7-L")]
        for key, label in choices:
            b = QPushButton(label)
            b.setAutoDefault(False)
            b.clicked.connect(lambda _c=False, k=key: self._choose(k))
            row.addWidget(b)
            self.buttons[key] = b
        self.buttons[choices[0][0]].setDefault(True)       # the way forward: Enter, and the accent border
        col.addLayout(row)

    def _choose(self, key: str):
        self.choice = key
        self.accept()
