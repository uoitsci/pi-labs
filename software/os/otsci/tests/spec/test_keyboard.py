"""Tests for keyboard and locale configuration."""
from pathlib import Path


class TestWayfireKeyboard:
    """Verify Wayfire keyboard settings."""

    def test_wayfire_keyboard_pc104(self, etc: Path):
        """Wayfire config should use pc104 keyboard model (not pc105)."""
        wayfire_dir = etc / "wayfire"
        if not wayfire_dir.exists():
            return  # Wayfire not installed, skip

        for ini_file in wayfire_dir.glob("*.ini"):
            content = ini_file.read_text()
            assert "pc105" not in content, f"{ini_file.name} still has pc105 (should be pc104)"

    def test_wayfire_keyboard_us(self, etc: Path):
        """Wayfire config should use US keyboard layout (not UK)."""
        wayfire_dir = etc / "wayfire"
        if not wayfire_dir.exists():
            return

        for ini_file in wayfire_dir.glob("*.ini"):
            content = ini_file.read_text()
            # Check for UK layout indicators
            assert "xkb_layout uk" not in content.lower(), f"{ini_file.name} still has UK layout"


class TestLabwcKeyboard:
    """Verify labwc keyboard settings."""

    def test_labwc_environment_keyboard(self, etc: Path):
        """Labwc environment should have US keyboard."""
        env_file = etc / "xdg" / "labwc" / "environment"
        if not env_file.exists():
            return  # labwc not installed

        content = env_file.read_text()
        assert "pc105" not in content, "labwc environment still has pc105"
        assert "gb" not in content.lower(), "labwc environment still has GB layout"

    def test_labwc_numlock_on(self, etc: Path):
        """Labwc should have numlock enabled."""
        rc_file = etc / "xdg" / "labwc" / "rc.xml"
        if not rc_file.exists():
            return

        content = rc_file.read_text()
        assert "<numlock>on</numlock>" in content, "Numlock not enabled in labwc rc.xml"


class TestDefaultKeyboard:
    """Verify default keyboard configuration."""

    def test_default_keyboard_us(self, etc: Path):
        """Default keyboard config should be US layout."""
        kbd_file = etc / "default" / "keyboard"
        if not kbd_file.exists():
            return

        content = kbd_file.read_text()
        # Should have US layout, not GB
        if "XKBLAYOUT" in content:
            assert "us" in content.lower() or "gb" not in content.lower(), "Keyboard not set to US"
