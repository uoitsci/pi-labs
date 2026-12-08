"""Fixtures for boot tests: one booted guest per test module.

Run (as root, arm64 host or container):
    python3 -m pytest otsci/tests/boot --boot-rootfs=pi-gen/work/otsci/standalone/rootfs
or `make boot-test` / `make container-boot-test`.
"""
import os
from pathlib import Path

import pytest

from .guest import Guest

USER = "science"


def pytest_addoption(parser):
    parser.addoption("--boot-rootfs", default=os.environ.get("OTSCI_BOOT_ROOTFS"),
                     help="rootfs directory to boot (standalone image rootfs)")
    parser.addoption("--artifacts", default=os.environ.get("OTSCI_ARTIFACTS", "artifacts"),
                     help="where to save screenshots and logs")


@pytest.fixture(scope="session")
def artifacts(request) -> Path:
    path = Path(request.config.getoption("--artifacts")).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


# One guest per test module, never two at once: guests share the host's
# network, so a second one's SSH/VNC ports clash and its boot hangs.
@pytest.fixture(scope="module")
def guest(request, artifacts):
    rootfs = request.config.getoption("--boot-rootfs")
    if not rootfs:
        pytest.skip("no --boot-rootfs given")
    rootfs = Path(rootfs)
    if os.geteuid() != 0:
        pytest.skip("boot tests need root (systemd-nspawn)")
    # Scratch must not be on overlayfs: keep it next to the rootfs (pi-gen work dir)
    g = Guest(rootfs, rootfs.parent.parent / ".boot-test")
    g.state = g.start()
    # Keep the user's systemd instance and /run/user/<uid> alive between the
    # short `su -l` sessions the tests use (LightDM would hold a session open).
    g.run(f"loginctl enable-linger {USER}", check=True)
    yield g
    (artifacts / f"boot-journal-{request.module.__name__.split('.')[-1]}.txt").write_text(
        g.run("journalctl -b --no-pager -o short-monotonic", timeout=60).stdout)
    g.stop()


@pytest.fixture(scope="session")
def user():
    return USER
