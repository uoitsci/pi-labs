"""Power cut mid-session: per-session state in RAM, notebooks recoverable.

Students' Pis switch off when a circuit shorts, and they rarely log out. See
otsci/03-session and otsci/02-jupyter; the running behaviour is tested in
boot/test_power_cut.py.
"""
import json
from pathlib import Path

import pytest


@pytest.fixture
def firefox(rootfs: Path):
    """Firefox-only checks: the rpi-image-gen build ships Chromium alone."""
    if not (rootfs / "usr/lib/firefox").exists():
        pytest.skip("Firefox not installed")


def _diversions(rootfs: Path) -> dict[str, str]:
    lines = (rootfs / "var/lib/dpkg/diversions").read_text().splitlines()
    return {lines[i]: lines[i + 1] for i in range(0, len(lines) - 2, 3)}


def test_firefox_launcher_diverted_and_wrapped(rootfs: Path, firefox):
    assert _diversions(rootfs).get("/usr/bin/firefox") == "/usr/bin/firefox.real"
    assert (rootfs / "usr/bin/firefox.real").is_symlink()
    wrapper = rootfs / "usr/bin/firefox"
    assert not wrapper.is_symlink() and wrapper.stat().st_mode & 0o111
    text = wrapper.read_text()
    assert '--profile "$XDG_RUNTIME_DIR/firefox"' in text
    assert "exec /usr/bin/firefox.real" in text


def test_chromium_profile_in_ram(etc: Path):
    text = (etc / "chromium.d/50-otsci-profile-in-ram").read_text()
    assert "--user-data-dir=$XDG_RUNTIME_DIR/chromium" in text


def test_firefox_policy(etc: Path, firefox):
    policies = json.loads((etc / "firefox/policies/policies.json").read_text())["policies"]
    assert policies["DontCheckDefaultBrowser"] is True
    assert policies["OverrideFirstRunPage"] == ""
    assert policies["Preferences"]["browser.cache.disk.enable"]["Value"] is False
    # Lab Pis have 2 GB: uBlock Origin alone was ~400 MB, the new-tab page ~115 MB
    assert policies["ExtensionSettings"]["uBlock0@raymondhill.net"]["installation_mode"] == "blocked"
    assert policies["NewTabPage"] is False
    assert policies["Preferences"]["browser.newtab.preload"]["Value"] is False


def test_cache_in_ram(etc: Path):
    env = (etc / "xdg/labwc/environment").read_text()
    assert "XDG_CACHE_HOME=${XDG_RUNTIME_DIR}/cache" in env


def test_runtime_dir_size(etc: Path):
    conf = (etc / "systemd/logind.conf.d/otsci-runtime-dir.conf").read_text()
    assert "RuntimeDirectorySize=25%" in conf


def test_power_reason_logged_at_boot(etc: Path):
    unit = etc / "systemd/system/otsci-power-reason.service"
    assert "ExecStart=/usr/bin/rpi-pmic" in unit.read_text()
    assert (etc / "systemd/system/multi-user.target.wants/otsci-power-reason.service").is_symlink()


def test_jupyter_autosave_30s(rootfs: Path):
    overrides = json.loads(
        (rootfs / "usr/local/share/jupyter/lab/settings/overrides.json").read_text())
    assert overrides["@jupyterlab/docmanager-extension:plugin"]["autosaveInterval"] == 30


def test_jupyter_no_news_prompt(rootfs: Path):
    """No "get notified about Jupyter news?" prompt on every login."""
    overrides = json.loads(
        (rootfs / "usr/local/share/jupyter/lab/settings/overrides.json").read_text())
    assert overrides["@jupyterlab/apputils-extension:notification"]["fetchNews"] == "false"


def test_jupyterlab_autostart_and_menu(etc: Path, rootfs: Path):
    for entry in [etc / "xdg/autostart/otsci-jupyterlab.desktop",
                  rootfs / "usr/share/applications/otsci-jupyterlab.desktop"]:
        assert "Exec=jupyter-lab" in entry.read_text().splitlines()


def test_one_jupyterlab_menu_entry(rootfs: Path):
    """Only our menu entry: not also the one the jupyterlab wheel ships."""
    entries = [p for d in ("usr/share/applications", "usr/local/share/applications")
               for p in (rootfs / d).glob("*.desktop")
               if "Name=JupyterLab" in p.read_text().splitlines()
               and "NoDisplay=true" not in p.read_text().splitlines()]
    assert [p.name for p in entries] == ["otsci-jupyterlab.desktop"], entries


def test_launcher_recovers_notebooks(rootfs: Path):
    text = (rootfs / "usr/local/bin/jupyter-lab").read_text()
    assert "def recover_notebooks" in text and "recover_notebooks(os.getcwd())" in text
