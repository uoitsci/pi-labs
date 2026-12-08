"""Tests for desktop wallpapers and greeter configuration."""
from pathlib import Path


FILES = Path(__file__).resolve().parents[2] / "01-desktop" / "files" / "usr" / "share" / "rpd-wallpaper"


def configured(path: Path, key: str) -> str:
    for line in path.read_text().splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip()
    raise AssertionError(f"{key} not set in {path}")


class TestWallpapers:
    """The desktop and login screen are configured to show the Ontario Tech images.

    (Checking that files exist isn't enough: Trixie changed the default
    wallpaper name, so overwritten stock files were silently never shown.)
    """

    def test_desktop_wallpaper_configured(self, rootfs: Path):
        configs = sorted((rootfs / "etc/xdg/pcmanfm/default").glob("desktop-items-*.conf"))
        assert configs
        for conf in configs:
            assert configured(conf, "wallpaper") == "/usr/share/rpd-wallpaper/otsci-desktop.jpg", conf.name

    def test_login_wallpaper_configured(self, etc: Path):
        assert configured(etc / "lightdm/pi-greeter.conf", "wallpaper") == \
            "/usr/share/rpd-wallpaper/otsci-login.jpg"

    def test_wallpaper_files_are_ours(self, rootfs: Path):
        wp = rootfs / "usr/share/rpd-wallpaper"
        assert (wp / "otsci-desktop.jpg").read_bytes() == \
            (FILES / "otsci-desktop.jpg").read_bytes()
        assert (wp / "otsci-login.jpg").read_bytes() == \
            (FILES / "otsci-login.jpg").read_bytes()


class TestPanel:
    def test_no_updater_widget(self, etc: Path):
        """The updater asks lab users for an admin password at every login."""
        widgets = configured(etc / "xdg/wf-panel-pi/wf-panel-pi.ini", "widgets_right").split()
        assert "updater" not in widgets, widgets
        assert "clock" in widgets, widgets

    def test_clock_12_hour(self, etc: Path):
        """System defaults for a plugin live in a section named after it
        ([clock] time_format); `clock_time_format` only works in user files."""
        import configparser
        ini = configparser.ConfigParser(interpolation=None, strict=False)
        ini.read(etc / "xdg/wf-panel-pi/wf-panel-pi.ini")
        assert ini.get("clock", "time_format", fallback=None) == "%-I:%M %p"


class TestGreeter:
    """Verify LightDM greeter configuration."""

    def test_greeter_translation(self, rootfs: Path):
        """pi-greeter translation should be installed."""
        mo_file = rootfs / "usr" / "share" / "locale" / "en_CA" / "LC_MESSAGES" / "pi-greeter.mo"
        assert mo_file.exists(), "pi-greeter.mo translation not found"

    def test_default_user_image(self, rootfs: Path):
        """Default user image should be set."""
        # Check both possible locations
        image1 = rootfs / "usr" / "share" / "pixmaps" / "default-user.png"
        image2 = rootfs / "var" / "lib" / "AccountsService" / "icons" / "science"
        assert image1.exists() or image2.exists(), "Default user image not found"


def test_default_browser(etc: Path, rootfs: Path):
    """x-www-browser (and, where we set it system-wide, the http handler) is
    the browser the image ships: Firefox (pi-gen) or Chromium (rpi-image-gen)."""
    link = etc / "alternatives" / "x-www-browser"
    assert link.is_symlink(), link
    target = str(link.readlink())
    assert target in ("/usr/bin/firefox", "/usr/bin/chromium"), target
    assert (rootfs / target.lstrip("/")).exists(), f"{target} not installed"
    mimeapps = etc / "xdg" / "mimeapps.list"
    if mimeapps.exists():
        desktop = Path(target).name + ".desktop"
        assert (rootfs / "usr/share/applications" / desktop).exists(), desktop
        for key in ("text/html", "x-scheme-handler/http", "x-scheme-handler/https"):
            assert f"{key}={desktop}" in mimeapps.read_text().splitlines(), key
