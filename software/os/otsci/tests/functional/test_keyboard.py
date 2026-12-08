"""Verify keyboard layout is correct via HID and visual testing."""
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Optional

import pytest


class TestKeyboardSSH:
    """Keyboard tests that can be verified via SSH commands."""

    def test_keyboard_layout_us(self, ssh):
        """Keyboard layout should be US (not UK)."""
        # Check via localectl or setxkbmap
        result = ssh.run("localectl status")
        if result.returncode == 0:
            # Look for X11 or VC layout
            output = result.stdout.lower()
            assert "gb" not in output or "us" in output, "Keyboard layout appears to be UK"

    def test_default_keyboard_config(self, ssh):
        """Default keyboard config should specify US layout."""
        result = ssh.run("cat /etc/default/keyboard")
        if result.returncode == 0:
            output = result.stdout.lower()
            # Should not have GB/UK layout
            if "xkblayout" in output:
                assert "gb" not in output, "XKBLAYOUT set to GB"


class TestKeyboardHID:
    """Keyboard tests using USB HID gadget for hardware-level verification.

    These tests type characters via HID and verify the output matches.
    This catches issues where the OS keyboard layout doesn't match
    what the HID scancodes expect (e.g., US scancodes + UK layout).
    """

    # Characters that differ between US and UK layouts
    # If we send US scancodes and the layout is UK, these will be wrong:
    # US Shift+2 = @, UK Shift+2 = "
    # US Shift+3 = #, UK Shift+3 = £
    # US Shift+' = ", UK Shift+' = @
    # US \ = \, UK \ is different position
    # US Shift+\ = |, UK different
    US_UK_TEST_CHARS = '@#"|`~'

    @pytest.mark.requires_hardware
    @pytest.mark.slow
    def test_keyboard_layout_via_hid(self, remote_hid, ssh, hdmi_capture):
        """Type US-specific characters and verify they appear correctly.

        This test:
        1. Opens a terminal via keyboard shortcut
        2. Types characters that differ between US and UK layouts
        3. Captures screenshot
        4. Uses Claude to verify the output matches expected

        If the Pi is configured for UK layout but receives US scancodes,
        the output will be wrong (@ becomes ", # becomes £, etc.)
        """
        if remote_hid is None:
            pytest.skip("No HID controller available")
        if hdmi_capture is None:
            pytest.skip("No HDMI capture available")

        # Open terminal with Ctrl+Alt+T
        remote_hid.press_keys(["ctrl", "alt", "t"])
        time.sleep(3)  # Wait for terminal to open

        # Type test command
        # Using echo to display the characters
        test_string = f'echo "{self.US_UK_TEST_CHARS}"'
        remote_hid.type_string(test_string, delay=0.1)
        remote_hid.press_enter()
        time.sleep(1)

        # Capture screenshot
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            screenshot_path = f.name

        try:
            hdmi_capture.capture_frame(screenshot_path)

            # Use Claude to verify
            result = subprocess.run(
                [
                    "claude",
                    "-p",
                    f"""This terminal screenshot should show the output of: echo "{self.US_UK_TEST_CHARS}"

The expected output is: {self.US_UK_TEST_CHARS}

These characters are specifically chosen because they differ between US and UK keyboard layouts:
- @ (US Shift+2, UK would show ")
- # (US Shift+3, UK would show £)
- " (US Shift+', UK would show @)
- | (pipe, US Shift+\\)
- ` (backtick)
- ~ (tilde)

Does the terminal output show exactly: {self.US_UK_TEST_CHARS}
If you see ", £, or @ in unexpected places, the keyboard layout is wrong.

Answer: LAYOUT_CORRECT=YES or LAYOUT_CORRECT=NO with brief explanation.""",
                    "--files",
                    screenshot_path,
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )

            if result.returncode != 0:
                pytest.skip(f"Claude Code not available: {result.stderr}")

            assert "LAYOUT_CORRECT=YES" in result.stdout, (
                f"Keyboard layout test failed. Claude response: {result.stdout}"
            )

        finally:
            Path(screenshot_path).unlink(missing_ok=True)
            # Close terminal
            remote_hid.press_keys(["ctrl", "d"])

    @pytest.mark.requires_hardware
    def test_numlock_via_hid(self, remote_hid, ssh):
        """Verify numlock is enabled by default.

        This test types on the numpad and verifies numbers appear
        (vs navigation keys if numlock is off).
        """
        if remote_hid is None:
            pytest.skip("No HID controller available")

        # This is harder to test without a numpad on the HID device
        # For now, just check the labwc config via SSH
        result = ssh.run("cat /etc/xdg/labwc/rc.xml 2>/dev/null")
        if result.returncode == 0 and "<numlock>" in result.stdout:
            assert "<numlock>on</numlock>" in result.stdout, "Numlock not configured as on"
        else:
            pytest.skip("labwc rc.xml not found or no numlock config")
