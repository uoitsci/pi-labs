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
    # Ours (pi-gen) or rpi-image-gen's openssh-server layer's. Absolute symlinks
    # into the rootfs: check the links themselves, not their targets on this host.
    units = ("otsci-ssh-hostkeys.service", "ssh-hostkeys-generate.service")
    enabled = [link for link in (etc / "systemd" / "system").glob("*.wants/*")
               if link.name in units and link.is_symlink()]
    assert enabled, "per-boot host key unit not enabled"


def test_nfs_root_path(rootfs: Path):
    cmdline = (rootfs / "boot" / "firmware" / "cmdline.txt").read_text()
    words = cmdline.split()
    assert "root=/dev/nfs" in words, cmdline
    nfsroot = [w for w in words if w.startswith("nfsroot=")]
    assert len(nfsroot) == 1 and ",vers=4" in nfsroot[0], cmdline
    assert "rw" in words, "the initramfs overlay needs the NFS root mounted rw"


def test_cloud_init_disabled(etc: Path):
    """Nothing for cloud-init to do on netboot, and its state is lost each boot."""
    if not (etc / "cloud").exists():
        return  # not installed
    assert (etc / "cloud" / "cloud-init.disabled").exists()


def test_zram_swap(rootfs: Path):
    """Swap compressed in RAM (2 GB Pis), never a swap file on the RAM overlay."""
    conf = (rootfs / "etc/rpi/swap.conf.d/otsci-netboot.conf").read_text()
    assert "Mechanism=zram" in conf.splitlines()
    assert (rootfs / "usr/lib/systemd/system-generators/rpi-swap-generator").exists()
