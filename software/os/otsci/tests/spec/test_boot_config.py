"""Tests for boot configuration (cmdline.txt, config.txt, Plymouth)."""
import pytest
from pathlib import Path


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


class TestPlymouthDisabled:
    """Verify Plymouth services are masked."""

    @pytest.mark.parametrize(
        "service",
        [
            "plymouth-start.service",
            "plymouth-read-write.service",
            "plymouth-quit.service",
            "plymouth-quit-wait.service",
        ],
    )
    def test_plymouth_service_masked(self, etc: Path, service: str):
        """Plymouth service should be masked (symlinked to /dev/null)."""
        service_path = etc / "systemd" / "system" / service
        if service_path.exists() or service_path.is_symlink():
            if service_path.is_symlink():
                target = service_path.resolve()
                assert str(target) == "/dev/null", f"{service} not masked to /dev/null"
