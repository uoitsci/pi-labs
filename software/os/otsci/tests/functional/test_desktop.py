"""Verify desktop loads correctly via HDMI capture."""
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

import pytest


class TestDesktop:
    """Tests for desktop environment verification."""

    @pytest.mark.requires_hardware
    def test_screen_not_blank(self, hdmi_capture):
        """Screen should not be blank/black after boot."""
        if hdmi_capture is None:
            pytest.skip("No HDMI capture available")

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            screenshot_path = f.name

        try:
            hdmi_capture.capture_frame(screenshot_path)
            assert not hdmi_capture.is_blank_screen(screenshot_path), "Screen appears blank"
        finally:
            Path(screenshot_path).unlink(missing_ok=True)

    @pytest.mark.requires_hardware
    def test_desktop_brightness(self, hdmi_capture):
        """Desktop should have reasonable brightness (not all black/white)."""
        if hdmi_capture is None:
            pytest.skip("No HDMI capture available")

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            screenshot_path = f.name

        try:
            hdmi_capture.capture_frame(screenshot_path)
            brightness = hdmi_capture.get_mean_brightness(screenshot_path)
            # Should be between 10 (very dark) and 245 (very bright)
            assert 10 < brightness < 245, f"Unusual brightness level: {brightness}"
        finally:
            Path(screenshot_path).unlink(missing_ok=True)

    def test_display_server_running(self, ssh):
        """Display server (Wayland/X11) should be running."""
        # Check for labwc (Wayland) or Xorg
        result = ssh.run("pgrep -x labwc || pgrep -x Xorg || pgrep -x weston")
        assert result.returncode == 0, "No display server running"

    def test_desktop_session_active(self, ssh):
        """Desktop session should be active."""
        # Check loginctl for graphical session
        result = ssh.run("loginctl show-session $(loginctl | grep seat | awk '{print $1}') -p Type 2>/dev/null || echo 'Type=unknown'")
        # Should show Type=wayland or Type=x11
        if "Type=wayland" in result.stdout or "Type=x11" in result.stdout:
            return
        # Alternative: check for desktop process
        result = ssh.run("pgrep -f 'pcmanfm|lxpanel|wayfire|labwc'")
        assert result.returncode == 0, "No desktop session processes found"


class TestDesktopWithClaude:
    """Desktop tests using Claude Code for visual analysis.

    These tests capture screenshots and use Claude to analyze them.
    Requires Claude Code CLI to be installed and configured.
    """

    @pytest.mark.requires_hardware
    @pytest.mark.slow
    def test_wallpaper_correct(self, hdmi_capture):
        """Desktop should show Ontario Tech wallpaper."""
        if hdmi_capture is None:
            pytest.skip("No HDMI capture available")

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            screenshot_path = f.name

        try:
            hdmi_capture.capture_frame(screenshot_path)

            # Use Claude Code to analyze
            result = subprocess.run(
                [
                    "claude",
                    "-p",
                    "Does this screenshot show Ontario Tech University branding "
                    "(blue/white colors, OTU logo, or Ontario Tech text)? "
                    "Answer with just YES or NO.",
                    "--files",
                    screenshot_path,
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )

            if result.returncode != 0:
                pytest.skip(f"Claude Code not available: {result.stderr}")

            assert "YES" in result.stdout.upper(), "Ontario Tech branding not detected"
        finally:
            Path(screenshot_path).unlink(missing_ok=True)

    @pytest.mark.requires_hardware
    @pytest.mark.slow
    def test_no_error_dialogs(self, hdmi_capture):
        """No error dialogs should be visible on desktop."""
        if hdmi_capture is None:
            pytest.skip("No HDMI capture available")

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            screenshot_path = f.name

        try:
            hdmi_capture.capture_frame(screenshot_path)

            result = subprocess.run(
                [
                    "claude",
                    "-p",
                    "Are there any error dialogs, crash reporters, or warning popups "
                    "visible in this screenshot? Answer with just YES or NO.",
                    "--files",
                    screenshot_path,
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )

            if result.returncode != 0:
                pytest.skip(f"Claude Code not available: {result.stderr}")

            assert "NO" in result.stdout.upper(), "Error dialog detected on desktop"
        finally:
            Path(screenshot_path).unlink(missing_ok=True)
