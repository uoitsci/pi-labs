"""Tests for desktop wallpapers and greeter configuration."""
from pathlib import Path


class TestWallpapers:
    """Verify desktop wallpapers are installed."""

    def test_rpisystem_wallpaper_exists(self, rootfs: Path):
        """RPiSystem.png wallpaper should exist."""
        wallpaper = rootfs / "usr" / "share" / "rpd-wallpaper" / "RPiSystem.png"
        assert wallpaper.exists(), "RPiSystem.png wallpaper not found"

    def test_rpisystem_wallpaper_replaced(self, rootfs: Path):
        """RPiSystem.png wallpaper should be Ontario Tech branded (not default small image)."""
        wallpaper = rootfs / "usr" / "share" / "rpd-wallpaper" / "RPiSystem.png"
        # Ontario Tech image is ~300KB+, default is smaller
        size = wallpaper.stat().st_size
        assert size > 100000, f"Wallpaper seems too small ({size} bytes), may not be replaced"

    def test_fisherman_wallpaper_exists(self, rootfs: Path):
        """fisherman.jpg wallpaper should exist."""
        wallpaper = rootfs / "usr" / "share" / "rpd-wallpaper" / "fisherman.jpg"
        assert wallpaper.exists(), "fisherman.jpg wallpaper not found"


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
