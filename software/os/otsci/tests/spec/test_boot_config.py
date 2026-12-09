"""Tests for boot configuration (cmdline.txt, config.txt, Plymouth)."""
import os
from pathlib import Path

import pytest


class TestCmdlineTxt:
    """Verify cmdline.txt modifications."""

    def test_splash_removed(self, boot_firmware: Path):
        """'splash' keyword should be removed from cmdline.txt."""
        cmdline = boot_firmware / "cmdline.txt"
        assert cmdline.exists(), "cmdline.txt not found"
        content = cmdline.read_text()
        words = content.split()
        assert "splash" not in words, "splash should be removed from cmdline.txt"

    def test_quiet_removed(self, boot_firmware: Path):
        """'quiet' keyword should be removed from cmdline.txt."""
        cmdline = boot_firmware / "cmdline.txt"
        content = cmdline.read_text()
        words = content.split()
        assert "quiet" not in words, "quiet should be removed from cmdline.txt"

    def test_hdmi_configuration(self, boot_firmware: Path):
        """HDMI should be configured for 1080p@60Hz on port 0."""
        cmdline = boot_firmware / "cmdline.txt"
        content = cmdline.read_text()
        assert "video=HDMI-A-1:1920x1080@60D" in content, "HDMI configuration missing"

class TestConfigTxt:
    """Verify config.txt modifications."""

    def test_splash_disabled(self, boot_firmware: Path):
        """Splash screen should be disabled in config.txt."""
        config = boot_firmware / "config.txt"
        assert config.exists(), "config.txt not found"
        content = config.read_text()
        assert "disable_splash=1" in content, "disable_splash=1 not found in config.txt"

    def test_i2c_enabled(self, boot_firmware: Path):
        """I2C should be enabled in config.txt."""
        config = boot_firmware / "config.txt"
        content = config.read_text()
        assert "dtparam=i2c_arm=on" in content, "I2C not enabled in config.txt"


PLYMOUTH_UNITS = ("plymouth-start.service", "plymouth-read-write.service",
                  "plymouth-quit.service", "plymouth-quit-wait.service")


def test_plymouth_disabled(boot_firmware: Path, etc: Path):
    """Plymouth never starts (kernel messages instead of a splash): turned off
    on the kernel command line (plymouth-start.service, the daemon, is
    conditioned on it; the other units only run client commands that do
    nothing without it), or its units masked."""
    if "plymouth.enable=0" in (boot_firmware / "cmdline.txt").read_text().split():
        return
    for unit in PLYMOUTH_UNITS:
        link = etc / "systemd" / "system" / unit
        assert link.is_symlink() and os.readlink(link) == "/dev/null", f"{unit} not masked"


def test_machine_id_empty(etc: Path):
    """No machine ID in the image: each Pi makes its own on its first boot (a
    netboot client at every boot), so no two share one (NetworkManager derives
    the DHCP client ID from it), and the first-boot units run. dbus's copy is
    the same file."""
    assert (etc / "machine-id").read_text() == ""
    dbus = etc.parent / "var/lib/dbus/machine-id"
    assert not dbus.exists() or (dbus.is_symlink() and os.readlink(dbus) == "/etc/machine-id")


def test_root_grows_to_fill_disk(rootfs: Path, boot_firmware: Path, is_netboot):
    """SD/USB image: the root grows to fill the card or drive at first boot,
    one way or the other."""
    if is_netboot:
        pytest.skip("netboot")
    wants = rootfs / "etc/systemd/system/sysinit.target.wants"
    if "resize" in (boot_firmware / "cmdline.txt").read_text().split():
        # Raspberry Pi OS (pi-gen): initramfs-tools' resize_early grows the
        # partition, rpi-resize.service the file system
        assert (wants / "rpi-resize.service").is_symlink()
        return
    # rpi-image-gen: otsci-growroot.service (growpart, then systemd-growfs-root)
    assert (wants / "otsci-growroot.service").is_symlink()
    assert (rootfs / "usr/bin/growpart").exists()
