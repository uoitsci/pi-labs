"""Netboot root: things every client shares because they all boot one rootfs."""
from pathlib import Path

import pytest

pytestmark = pytest.mark.usefixtures("netboot_only")


def test_machine_id_empty(etc: Path):
    """Empty -> each boot gets its own random ID (not the build's, not a first boot)."""
    assert (etc / "machine-id").read_text() == ""


def test_ssh_host_keys_generated_per_boot(etc: Path):
    """No private host key in the shared rootfs; a unit generates one each boot
    (the stock keygen units only run on a first boot, which netboot never has)."""
    assert not list((etc / "ssh").glob("ssh_host_*_key")), "host private key baked into rootfs"
    wants = etc / "systemd" / "system" / "ssh.service.wants" / "otsci-ssh-hostkeys.service"
    # absolute symlink into the rootfs: check the link itself, not its target on this host
    assert wants.is_symlink(), "per-boot host key unit not enabled"


def test_nfs_root_path(rootfs: Path):
    cmdline = (rootfs / "boot" / "firmware" / "cmdline.txt").read_text()
    assert "nfsroot=" in cmdline
    assert "/work/otsci-netboot/piserver/rootfs" in cmdline, cmdline


def test_cloud_init_disabled(etc: Path):
    """Nothing for cloud-init to do on netboot, and its state is lost each boot."""
    assert (etc / "cloud" / "cloud-init.disabled").exists()


def test_zram_swap(rootfs: Path):
    """Swap compressed in RAM (2 GB Pis), never a swap file on the RAM overlay."""
    conf = (rootfs / "etc/rpi/swap.conf.d/otsci-netboot.conf").read_text()
    assert "Mechanism=zram" in conf.splitlines()
    assert (rootfs / "usr/lib/systemd/system-generators/rpi-swap-generator").exists()
