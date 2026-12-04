"""PR7-L's farewell: PR7-H's TAGS section is PR7-L now. What's offered depends on the PR7-H installed; nothing here
touches the registry, starts a program or opens a page (all replaced)."""

import pytest

from pr7l import family, farewell, settings


def entries(pr7h_version=None, uninstall='"C:\\Users\\me\\AppData\\Local\\Programs\\PR7-L\\unins000.exe"'):
    def reader(hive, key):
        if family.APPS["PR7-H"] in key:
            return {"DisplayVersion": pr7h_version, "InstallLocation": "C:\\PR7-H"} if pr7h_version else None
        if family.APPS["PR7-L"] in key:
            return {"UninstallString": uninstall, "DisplayVersion": "0.10.0", "InstallLocation": "C:\\PR7-L"}
        return None
    return reader


@pytest.mark.parametrize("version, state", [("0.8.0", "ready"), ("0.10.2", "ready"), ("1.0", "ready"),
                                            ("0.7.0", "old"), (None, "missing")])
def test_which_pr7h(version, state):
    assert farewell.pr7h_state(entries(version)) == state


def test_uninstaller_from_the_entry():
    assert farewell.uninstall_command(entries("0.8.0")) == ["C:\\Users\\me\\AppData\\Local\\Programs\\PR7-L\\unins000.exe"]
    assert farewell.uninstall_command(entries("0.8.0", uninstall="")) is None
    started = []
    assert farewell.uninstall(entries("0.8.0"), popen=lambda cmd, **k: started.append(cmd))
    assert started == [["C:\\Users\\me\\AppData\\Local\\Programs\\PR7-L\\unins000.exe"]]


def test_texts_say_what_happens():
    for state in ("ready", "old", "missing"):
        heading, body = farewell.text(state)
        assert heading == "PR7-L IS NOW PART OF PR7-H" and "TAGS" in body
    assert "older than 0.8" in farewell.text("old")[1]
    assert "brings over" in farewell.text("ready")[1] and "brings over" in farewell.text("missing")[1]


@pytest.fixture
def world(qapp, monkeypatch):
    settings.set(farewell.DISMISSED, False)
    got = {"launched": [], "uninstalled": 0, "urls": []}
    monkeypatch.setattr(farewell, "pr7h_state", lambda reader=None: got.get("state", "ready"))
    monkeypatch.setattr(farewell.family, "launch", lambda app, args: got["launched"].append((app, args)) or True)
    monkeypatch.setattr(farewell, "uninstall", lambda reader=None, popen=None: got.__setitem__(
        "uninstalled", got["uninstalled"] + 1) or True)
    monkeypatch.setattr("PySide6.QtGui.QDesktopServices.openUrl", lambda url: got["urls"].append(url.toString()))
    yield got
    settings.set(farewell.DISMISSED, False)


def test_open_pr7h_takes_the_files_to_tags(world):
    assert farewell.run(["C:\\Music\\Album"], ask=lambda s: ("open", False)) == "quit"
    assert world["launched"] == [("PR7-H", ["--tags", "C:\\Music\\Album"])] and world["uninstalled"] == 0


def test_uninstall_opens_pr7h_then_the_uninstaller(world):
    assert farewell.run([], ask=lambda s: ("uninstall", False)) == "quit"
    assert world["launched"] == [("PR7-H", ["--tags"])] and world["uninstalled"] == 1


def test_keep_and_dont_show_again(world):
    asked = []
    assert farewell.run([], ask=lambda s: asked.append(s) or ("keep", True)) == "keep"
    assert farewell.run([], ask=lambda s: asked.append(s) or ("open", False)) == "keep"   # not asked again
    assert asked == ["ready"] and world["launched"] == []


def test_without_pr7h_it_points_to_the_download(world):
    world["state"] = "missing"
    assert farewell.run([], ask=lambda s: ("get", False)) == "keep"         # PR7-L carries on meanwhile
    assert world["urls"] == [farewell.PR7H_RELEASES] and world["launched"] == []


def test_the_dialog_offers_uninstall_only_with_tags(qapp):
    ready = farewell.FarewellDialog("ready")
    assert list(ready.buttons) == ["open", "uninstall", "keep"] and ready.buttons["open"].isDefault()
    ready.buttons["uninstall"].click()
    assert ready.choice == "uninstall"
    for state in ("old", "missing"):
        dlg = farewell.FarewellDialog(state)
        assert list(dlg.buttons) == ["get", "keep"] and dlg.buttons["get"].isDefault()
