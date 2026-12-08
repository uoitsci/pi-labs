"""Verify Python packages actually import."""
import pytest


class TestPythonImports:
    """Tests for Python package imports."""

    @pytest.mark.parametrize(
        "module",
        [
            "adafruit_ht16k33",
            "adafruit_blinka",
            "adafruit_platformdetect",
            "jupyterlab",
            "nbgitpuller",
        ],
    )
    def test_module_imports(self, ssh, module: str):
        """Python module should import without error."""
        result = ssh.run(f'python3 -c "import {module}"')
        assert result.returncode == 0, f"Failed to import {module}: {result.stderr}"

    def test_adafruit_blinka_board(self, ssh):
        """Adafruit Blinka should detect the Pi board."""
        result = ssh.run('python3 -c "import board; print(board.board_id)"')
        assert result.returncode == 0, f"Failed to detect board: {result.stderr}"
        # Should identify as some kind of Raspberry Pi
        assert "RASPBERRY" in result.stdout.upper() or "RPI" in result.stdout.upper(), (
            f"Unexpected board ID: {result.stdout}"
        )

    def test_lgpio_available(self, ssh):
        """LGPIO library should be importable (for GPIO on Pi 5)."""
        result = ssh.run('python3 -c "import lgpio; print(lgpio.__version__)"')
        # lgpio may or may not be installed depending on Pi version
        # Just check it doesn't crash if it is installed
        if result.returncode != 0 and "No module named" in result.stderr:
            pytest.skip("lgpio not installed (may not be needed)")
        assert result.returncode == 0, f"lgpio import failed: {result.stderr}"
