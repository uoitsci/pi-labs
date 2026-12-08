"""Parse dpkg status file to check installed packages without running commands."""
from pathlib import Path
from typing import Optional


class DpkgStatusParser:
    """Parse dpkg status file to check installed packages.

    This allows checking package installation status by reading files
    directly from the rootfs, without needing to chroot or run dpkg.
    """

    def __init__(self, rootfs: Path):
        """Initialize with path to rootfs.

        Args:
            rootfs: Path to the root filesystem
        """
        self.status_file = rootfs / "var" / "lib" / "dpkg" / "status"
        self._packages: Optional[dict[str, str]] = None

    def _parse(self) -> None:
        """Parse the dpkg status file (lazy loading)."""
        if self._packages is not None:
            return

        self._packages = {}
        if not self.status_file.exists():
            return

        current_package = None
        current_status = None

        content = self.status_file.read_text()
        for line in content.split("\n"):
            if line.startswith("Package: "):
                current_package = line[9:].strip()
            elif line.startswith("Status: "):
                current_status = line[8:].strip()
                if current_package:
                    self._packages[current_package] = current_status
                    current_package = None

    def is_installed(self, package: str) -> bool:
        """Check if a package is installed.

        Args:
            package: Package name to check

        Returns:
            True if package is installed, False otherwise
        """
        self._parse()
        status = self._packages.get(package, "")
        return "install ok installed" in status

    def is_not_installed(self, package: str) -> bool:
        """Check if a package is NOT installed.

        Args:
            package: Package name to check

        Returns:
            True if package is not installed, False if it is installed
        """
        self._parse()
        return package not in self._packages or "install ok installed" not in self._packages.get(
            package, ""
        )

    def get_status(self, package: str) -> Optional[str]:
        """Get the status string for a package.

        Args:
            package: Package name to check

        Returns:
            Status string or None if package not found
        """
        self._parse()
        return self._packages.get(package)

    def list_installed(self) -> list[str]:
        """List all installed packages.

        Returns:
            List of installed package names
        """
        self._parse()
        return [pkg for pkg, status in self._packages.items() if "install ok installed" in status]
