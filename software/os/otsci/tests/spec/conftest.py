"""Pytest configuration and fixtures for OTSCI spec tests."""
import os
import pytest
from pathlib import Path

from .helpers.dpkg_parser import DpkgStatusParser


def pytest_addoption(parser):
    """Add command-line options for spec tests."""
    parser.addoption(
        "--rootfs-path",
        action="store",
        default=None,
        help="Path to the pi-gen rootfs directory to test",
    )


@pytest.fixture(scope="session")
def rootfs_path(request) -> Path:
    """Get the rootfs path from command line or environment.

    Returns:
        Path to the rootfs directory

    Raises:
        pytest.skip: If no rootfs path is provided
        pytest.fail: If the path doesn't exist
    """
    path = request.config.getoption("--rootfs-path")
    if path is None:
        path = os.environ.get("OTSCI_ROOTFS_PATH")
    if path is None:
        pytest.skip("No rootfs path provided. Use --rootfs-path or OTSCI_ROOTFS_PATH")

    rootfs = Path(path)
    if not rootfs.exists():
        pytest.fail(f"Rootfs path does not exist: {path}")
    if not rootfs.is_dir():
        pytest.fail(f"Rootfs path is not a directory: {path}")

    return rootfs


@pytest.fixture(scope="session")
def rootfs(rootfs_path) -> Path:
    """Alias for rootfs_path - direct Path object for file-based testing."""
    return rootfs_path


@pytest.fixture(scope="session")
def dpkg(rootfs_path) -> DpkgStatusParser:
    """Provide dpkg status parser for package checks."""
    return DpkgStatusParser(rootfs_path)


@pytest.fixture(scope="session")
def boot_firmware(rootfs_path) -> Path:
    """Path to boot/firmware directory."""
    return rootfs_path / "boot" / "firmware"


@pytest.fixture(scope="session")
def etc(rootfs_path) -> Path:
    """Path to etc directory."""
    return rootfs_path / "etc"


def nfs_root(cmdline: str) -> bool:
    """The kernel command line mounts the root over NFS: pi-gen's kernel form
    (root=/dev/nfs nfsroot=...) or dracut's (root=nfs4:server:/path)."""
    return any(w == "root=/dev/nfs" or w.startswith(("root=nfs:", "root=nfs4:"))
               for w in cmdline.split())


@pytest.fixture(scope="session")
def is_netboot(boot_firmware) -> bool:
    """True for the netboot (piserver) rootfs, False for the standalone image."""
    return nfs_root((boot_firmware / "cmdline.txt").read_text())


@pytest.fixture
def standalone_only(is_netboot):
    if is_netboot:
        pytest.skip("standalone image only (netboot removes the local user)")


@pytest.fixture
def netboot_only(is_netboot):
    if not is_netboot:
        pytest.skip("netboot rootfs only")
