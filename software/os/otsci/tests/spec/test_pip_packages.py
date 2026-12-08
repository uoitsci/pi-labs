"""Tests for Python packages installed via pip."""
import pytest
from pathlib import Path


class TestPythonPackages:
    """Verify pip packages are installed."""

    def _get_pip_packages(self, rootfs: Path) -> set[str]:
        """Get installed pip packages from site-packages directories.

        Args:
            rootfs: Path to the root filesystem

        Returns:
            Set of installed package names (normalized to lowercase)
        """
        packages = set()

        # Check system Python paths
        for python_dir in rootfs.glob("usr/lib/python3*/dist-packages"):
            for item in python_dir.iterdir():
                if item.suffix == ".dist-info":
                    # Extract package name from dist-info directory name
                    # Format: package_name-version.dist-info
                    pkg_name = item.name.split("-")[0].lower().replace("_", "-")
                    packages.add(pkg_name)

        # Also check local site-packages (pip --break-system-packages)
        for python_dir in rootfs.glob("usr/local/lib/python3*/dist-packages"):
            for item in python_dir.iterdir():
                if item.suffix == ".dist-info":
                    pkg_name = item.name.split("-")[0].lower().replace("_", "-")
                    packages.add(pkg_name)

        return packages

    @pytest.mark.parametrize(
        "package",
        [
            "adafruit-circuitpython-ht16k33",
            "adafruit-blinka",
            "adafruit-platformdetect",
            "jupyterlab",
            "nbgitpuller",
        ],
    )
    def test_pip_package_installed(self, rootfs: Path, package: str):
        """Required pip package should be installed."""
        packages = self._get_pip_packages(rootfs)
        # Normalize package name for comparison
        normalized = package.lower().replace("_", "-")
        assert normalized in packages, f"{package} not found in pip packages. Found: {sorted(packages)}"
