"""Verify boot completes successfully via UART monitoring."""
import pytest
from typing import Optional


class TestBootSequence:
    """Tests for boot sequence verification."""

    def test_no_kernel_panic(self, boot_log: Optional[str]):
        """Boot log should not contain kernel panic."""
        if boot_log is None:
            pytest.skip("No boot log available")

        assert "Kernel panic" not in boot_log, "Kernel panic detected in boot log"
        assert "Unable to mount root" not in boot_log, "Failed to mount root filesystem"

    def test_no_kernel_oops(self, boot_log: Optional[str]):
        """Boot log should not contain kernel oops."""
        if boot_log is None:
            pytest.skip("No boot log available")

        assert "kernel BUG" not in boot_log, "Kernel BUG detected"
        assert "RIP:" not in boot_log, "Kernel oops detected"

    def test_no_failed_services(self, boot_log: Optional[str]):
        """No systemd services should fail during boot."""
        if boot_log is None:
            pytest.skip("No boot log available")

        # Check for systemd failure markers
        assert "[FAILED]" not in boot_log, "Failed service detected in boot log"
        # More specific check
        lines_with_failed = [line for line in boot_log.split("\n") if "Failed to start" in line]
        assert len(lines_with_failed) == 0, f"Failed services: {lines_with_failed}"

    def test_no_out_of_memory(self, boot_log: Optional[str]):
        """Boot should not trigger OOM killer."""
        if boot_log is None:
            pytest.skip("No boot log available")

        assert "Out of memory" not in boot_log, "Out of memory condition detected"
        assert "oom-kill" not in boot_log.lower(), "OOM killer triggered"

    @pytest.mark.requires_hardware
    def test_boot_time_reasonable(self, boot_monitor):
        """Boot should complete within 90 seconds."""
        if boot_monitor is None:
            pytest.skip("No boot monitor available")

        duration = boot_monitor.boot_duration
        if duration is None:
            pytest.skip("Boot duration not recorded")

        assert duration < 90, f"Boot took too long: {duration:.1f} seconds"

    @pytest.mark.requires_hardware
    def test_ssh_available(self, boot_monitor):
        """SSH should be available after boot."""
        if boot_monitor is None:
            pytest.skip("No boot monitor available")

        assert boot_monitor.is_ssh_ready(), "SSH not available after boot"
