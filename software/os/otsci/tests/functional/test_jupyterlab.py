"""Verify JupyterLab actually works."""
import pytest
import time


class TestJupyterLab:
    """Tests for JupyterLab functionality."""

    def test_jupyterlab_version(self, ssh):
        """JupyterLab should report version."""
        result = ssh.run("jupyter-lab --version")
        assert result.returncode == 0, f"jupyter-lab --version failed: {result.stderr}"
        # Version should be a number like 4.0.0
        assert result.stdout.strip(), "Empty version output"

    def test_jupyterlab_importable(self, ssh):
        """JupyterLab should be importable."""
        result = ssh.run('python3 -c "import jupyterlab; print(jupyterlab.__version__)"')
        assert result.returncode == 0, f"Failed to import jupyterlab: {result.stderr}"

    @pytest.mark.slow
    def test_jupyterlab_starts(self, ssh):
        """JupyterLab should start without errors."""
        # Start in background with timeout
        # Using --no-browser and --ip=127.0.0.1 for headless testing
        ssh.run("timeout 15 jupyter-lab --no-browser --ip=127.0.0.1 --port=8899 &")
        time.sleep(5)

        # Check if it's listening
        result = ssh.run("curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8899")
        # Should get 302 redirect to login or 200
        # Or connection refused if not started (won't be 000)
        assert result.stdout.strip() != "000", "JupyterLab not responding"

        # Cleanup
        ssh.run("pkill -f 'jupyter-lab'")

    def test_gitpuller_installed(self, ssh):
        """nbgitpuller should be importable."""
        result = ssh.run('python3 -c "import nbgitpuller"')
        assert result.returncode == 0, f"Failed to import nbgitpuller: {result.stderr}"
