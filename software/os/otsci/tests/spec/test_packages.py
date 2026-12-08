"""Tests for APT package installation and removal."""
import pytest


class TestRequiredPackages:
    """Verify required packages from 00-packages are installed."""

    @pytest.mark.parametrize(
        "package",
        [
            "idle",
            "vim",
            "cmake",
            "mousepad",
            "lxtask",
            "galculator",
            "man-db",
            "manpages-dev",
        ],
    )
    def test_package_installed(self, dpkg, package: str):
        """Package from 00-packages should be installed."""
        assert dpkg.is_installed(package), f"{package} not installed"


class TestRemovedPackages:
    """Verify unwanted packages are removed."""

    def test_lynx_removed(self, dpkg):
        """Lynx browser should be removed."""
        assert dpkg.is_not_installed("lynx"), "lynx should be removed"

    @pytest.mark.parametrize(
        "package",
        [
            "cups",
            "cups-core-drivers",
            "cups-daemon",
            "cups-client",
            "cups-common",
        ],
    )
    def test_cups_removed(self, dpkg, package: str):
        """CUPS printing support should be removed."""
        assert dpkg.is_not_installed(package), f"{package} should be removed"

    def test_geany_removed(self, dpkg):
        """Geany editor should be removed."""
        assert dpkg.is_not_installed("geany"), "geany should be removed"


def test_dpkg_safe_io(rootfs):
    """The build's force-unsafe-io must not ship (power cuts during upgrades)."""
    for conf in (rootfs / "etc/dpkg/dpkg.cfg.d").glob("*"):
        assert "force-unsafe-io" not in conf.read_text().split(), conf
