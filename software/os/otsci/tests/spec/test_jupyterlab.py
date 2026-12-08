"""Tests for JupyterLab custom wrapper and configuration."""
import stat
from pathlib import Path


class TestJupyterLabWrapper:
    """Verify custom jupyter-lab wrapper script."""

    def test_wrapper_exists(self, rootfs: Path):
        """jupyter-lab wrapper should exist in /usr/local/bin."""
        wrapper = rootfs / "usr" / "local" / "bin" / "jupyter-lab"
        assert wrapper.exists(), "jupyter-lab wrapper not found at /usr/local/bin/jupyter-lab"

    def test_wrapper_executable(self, rootfs: Path):
        """jupyter-lab wrapper should be executable."""
        wrapper = rootfs / "usr" / "local" / "bin" / "jupyter-lab"
        mode = wrapper.stat().st_mode
        assert mode & stat.S_IXUSR, "jupyter-lab wrapper not executable by owner"
        assert mode & stat.S_IXGRP, "jupyter-lab wrapper not executable by group"
        assert mode & stat.S_IXOTH, "jupyter-lab wrapper not executable by others"

    def test_wrapper_is_python_script(self, rootfs: Path):
        """jupyter-lab wrapper should be a Python script."""
        wrapper = rootfs / "usr" / "local" / "bin" / "jupyter-lab"
        content = wrapper.read_text()
        assert content.startswith("#!/usr/bin/python3"), "wrapper should start with Python shebang"

    def test_wrapper_has_gitpuller(self, rootfs: Path):
        """Wrapper should include gitpuller integration."""
        wrapper = rootfs / "usr" / "local" / "bin" / "jupyter-lab"
        content = wrapper.read_text()
        assert "gitpuller" in content, "gitpuller not found in wrapper"

    def test_wrapper_pulls_pi_notebooks(self, rootfs: Path):
        """Wrapper should pull pi-notebooks repository."""
        wrapper = rootfs / "usr" / "local" / "bin" / "jupyter-lab"
        content = wrapper.read_text()
        assert "pi-notebooks" in content, "pi-notebooks repo not configured"
        assert "uoitsci" in content, "uoitsci org not found in wrapper"

    def test_wrapper_imports_main(self, rootfs: Path):
        """Wrapper should import and call jupyterlab main."""
        wrapper = rootfs / "usr" / "local" / "bin" / "jupyter-lab"
        content = wrapper.read_text()
        assert "from jupyterlab.labapp import main" in content, "Missing jupyterlab import"
        assert "sys.exit(main())" in content, "Missing sys.exit(main()) call"
