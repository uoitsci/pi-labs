"""The initramfs can find and mount the root the kernel command line names.

Read from the built image itself: boot tests run the rootfs in a container,
which never uses the initramfs, so this is the only check short of hardware."""
import re
from pathlib import Path

import pytest

from .helpers.initramfs import initramfs_files


@pytest.fixture(scope="module")
def root_arg(boot_firmware: Path) -> str:
    roots = [w for w in (boot_firmware / "cmdline.txt").read_text().split()
             if w.startswith("root=")]
    assert len(roots) == 1, roots
    return roots[0].removeprefix("root=")


@pytest.fixture(scope="module")
def initramfs(boot_firmware: Path) -> set:
    images = sorted(boot_firmware.glob("initramfs*"))
    assert images, "no initramfs in /boot/firmware"
    files = [initramfs_files(p) for p in images]
    # Every image must do the job; check the files all of them have
    return set.intersection(*files)


def has(files: set, *paths: str) -> list:
    """The paths (relative, either /usr/lib or /lib, /etc) missing from files."""
    def present(p):
        alts = {p, p.replace("usr/lib/", "lib/", 1), p.replace("etc/", "usr/lib/", 1)}
        return bool(alts & files)
    return [p for p in paths if not present(p)]


def test_root_by_slot(root_arg, initramfs):
    """SD/USB image: udev in the initramfs tags the boot device and names its
    root partition /dev/disk/by-slot/system (rpi-storage-binder, image layout)."""
    if not root_arg.startswith("/dev/disk/by-slot/"):
        pytest.skip(f"root={root_arg}")
    missing = has(initramfs, "usr/bin/rpi-bootdev-tag", "usr/bin/od",
                  "etc/udev/rules.d/99-rpi-00-bootdev.rules",
                  "etc/udev/rules.d/99-rpi-05-image.rules")
    assert not missing, missing


def test_root_by_partuuid(root_arg, initramfs):
    """SD/USB image: root by PARTUUID (any boot medium), resolved by udev's
    by-partuuid links in the initramfs; the disk signature's partition 2."""
    if not root_arg.startswith("PARTUUID="):
        pytest.skip(f"root={root_arg}")
    assert re.fullmatch(r"PARTUUID=[0-9a-f]{8}-02", root_arg), root_arg
    rules = [f for f in initramfs if f.endswith("rules.d/60-persistent-storage.rules")]
    assert rules, "udev's by-partuuid rules not in the initramfs"


def test_root_nfs_dracut(root_arg, initramfs):
    """Netboot (dracut): the network up with NetworkManager, the root mounted
    over NFSv4, and a RAM overlay put on it (rootovl)."""
    if not root_arg.startswith("nfs4:"):
        pytest.skip(f"root={root_arg}")
    missing = has(initramfs, "usr/libexec/nm-initrd-generator", "usr/sbin/NetworkManager",
                  "usr/sbin/nfsroot", "usr/sbin/mount.nfs4",
                  "var/lib/dracut/hooks/pre-pivot/10-overlay-mount.sh")
    assert not missing, missing


def test_one_initramfs_generator(dpkg, etc: Path):
    """With dracut, nothing of initramfs-tools is left (rpi-image-gen's hooks
    take the initramfs-tools path while /etc/initramfs-tools exists)."""
    if not dpkg.is_installed("dracut"):
        pytest.skip("initramfs-tools image")
    left = [p for p in ("initramfs-tools", "initramfs-tools-core", "klibc-utils")
            if not dpkg.is_not_installed(p)]
    assert not left, left
    assert not (etc / "initramfs-tools").exists()


def test_dracut_leaves_out_unused_modules(dpkg, initramfs):
    """No splash and no encrypted or device-mapper root, so dracut must leave
    those modules out (otsci-dracut's omit_dracutmodules): plymouth and
    cryptsetup are installed, so dracut would otherwise add them."""
    if not dpkg.is_installed("dracut"):
        pytest.skip("initramfs-tools image")
    unused = ("usr/sbin/plymouthd", "usr/bin/plymouth", "usr/sbin/dmsetup",
              "usr/sbin/crypt-run-generator")
    present = [p for p in unused if not has(initramfs, p)]
    assert not present, present


def test_plymouth_rebuilds_with_installed_generator(rootfs: Path):
    """plymouth-set-default-theme -R (a theme package's postinst) can rebuild the
    initramfs: Debian's plymouth-update-initrd calls update-initramfs, which
    trixie's dracut lacks, so the image must have one or replace the script."""
    script = rootfs / "usr/libexec/plymouth/plymouth-update-initrd"
    if not script.exists():
        pytest.skip("no plymouth")
    if (rootfs / "usr/sbin/update-initramfs").exists():
        return
    assert "update-initramfs -u" not in script.read_text(), "calls a missing update-initramfs"
