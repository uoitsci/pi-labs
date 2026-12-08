"""Tests for EEPROM update configuration."""
from pathlib import Path


class TestEEPROMConfig:
    """Verify EEPROM update files are prepared."""

    def test_pieeprom_upd_exists(self, boot_firmware: Path):
        """pieeprom.upd should exist for EEPROM update."""
        upd_file = boot_firmware / "pieeprom.upd"
        assert upd_file.exists(), "pieeprom.upd not found in /boot/firmware/"

    def test_pieeprom_sig_exists(self, boot_firmware: Path):
        """pieeprom.sig should exist for EEPROM verification."""
        sig_file = boot_firmware / "pieeprom.sig"
        assert sig_file.exists(), "pieeprom.sig not found in /boot/firmware/"

    def test_pieeprom_upd_not_empty(self, boot_firmware: Path):
        """pieeprom.upd should not be empty."""
        upd_file = boot_firmware / "pieeprom.upd"
        assert upd_file.stat().st_size > 0, "pieeprom.upd is empty"

    def test_pieeprom_sig_not_empty(self, boot_firmware: Path):
        """pieeprom.sig should not be empty."""
        sig_file = boot_firmware / "pieeprom.sig"
        assert sig_file.stat().st_size > 0, "pieeprom.sig is empty"
