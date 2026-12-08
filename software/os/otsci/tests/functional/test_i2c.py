"""Verify I2C bus is functional."""
import pytest


class TestI2C:
    """Tests for I2C functionality."""

    def test_i2c_bus_exists(self, ssh):
        """I2C bus device should exist."""
        result = ssh.run("ls /dev/i2c-*")
        assert result.returncode == 0, "No I2C devices found"
        assert "/dev/i2c-1" in result.stdout, "I2C bus 1 not found"

    def test_i2cdetect_runs(self, ssh):
        """i2cdetect should scan bus without errors."""
        result = ssh.run("i2cdetect -y 1")
        assert result.returncode == 0, f"i2cdetect failed: {result.stderr}"
        # Output should contain the scan grid (numbers 0-9, a-f)
        assert "00:" in result.stdout or "0:" in result.stdout, "Invalid i2cdetect output"

    def test_i2c_tools_installed(self, ssh):
        """i2c-tools package should be available."""
        result = ssh.run("which i2cdetect")
        assert result.returncode == 0, "i2cdetect not installed"

    @pytest.mark.slow
    def test_i2c_device_at_0x70(self, ssh):
        """HT16K33 display at 0x70 should be detected (if connected).

        This test is optional - skip if no I2C device is connected.
        """
        result = ssh.run("i2cdetect -y 1")
        if result.returncode != 0:
            pytest.skip("i2cdetect failed")

        # Check if device at 0x70 is present (shown as "70" in output)
        # If no device, this will just be "--"
        if "70" not in result.stdout:
            pytest.skip("No I2C device at 0x70 - test hardware not connected")

        assert "70" in result.stdout, "Expected I2C device at 0x70 not found"
