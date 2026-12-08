"""Tests for user configuration and sudo access."""
from pathlib import Path

import pytest


@pytest.mark.usefixtures("standalone_only")
class TestSudoConfiguration:
    """Verify sudo configuration for science user (standalone image only)."""

    RULE = "science ALL=(ALL) NOPASSWD: ALL"

    @pytest.fixture
    def sudoers(self, etc: Path) -> Path:
        """The sudoers.d file granting science passwordless sudo (pi-gen names it
        010_science-nopasswd, rpi-image-gen 010_rpi-nopasswd)."""
        for path in sorted((etc / "sudoers.d").glob("*")):
            if path.is_file() and self.RULE in path.read_text():
                return path
        pytest.fail(f"no /etc/sudoers.d file grants '{self.RULE}'")

    def test_sudoers_grants_passwordless_sudo(self, sudoers: Path):
        """Some sudoers.d file grants passwordless sudo to science."""
        assert sudoers.exists()

    def test_sudoers_permissions(self, sudoers: Path):
        """Sudoers file should be 0440 like every other sudoers.d entry."""
        mode = sudoers.stat().st_mode & 0o777
        assert mode == 0o440, f"Sudoers has wrong permissions: {oct(mode)}"


class TestEnvironmentVariables:
    """Verify environment variable settings."""

    def test_lg_wd_in_bashrc(self, etc: Path):
        """LG_WD should be exported in /etc/bash.bashrc."""
        bashrc = etc / "bash.bashrc"
        assert bashrc.exists(), "/etc/bash.bashrc not found"
        content = bashrc.read_text()
        assert "export LG_WD=/tmp" in content, "LG_WD not exported in bash.bashrc"

    def test_lg_wd_in_environment(self, etc: Path):
        """LG_WD should be set in /etc/environment for PAM sessions."""
        env_file = etc / "environment"
        assert env_file.exists(), "/etc/environment not found"
        content = env_file.read_text()
        assert "LG_WD=/tmp" in content, "LG_WD not set in /etc/environment"


class TestNetworkConfig:
    """Verify network configuration."""

    def test_hosts_has_piserver(self, etc: Path, netboot_only):
        """piserver should be defined in /etc/hosts."""
        hosts = etc / "hosts"
        assert hosts.exists(), "/etc/hosts not found"
        content = hosts.read_text()
        assert "piserver" in content, "piserver not in /etc/hosts"
        assert "172.16.192.138" in content, "piserver IP not correct"
