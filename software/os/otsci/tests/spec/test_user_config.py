"""Tests for user configuration and sudo access."""
from pathlib import Path

import pytest


@pytest.mark.usefixtures("standalone_only")
class TestSudoConfiguration:
    """Verify sudo configuration for science user (standalone image only)."""

    def test_sudoers_file_exists(self, etc: Path):
        """Passwordless sudo file for science user should exist."""
        sudoers = etc / "sudoers.d" / "010_science-nopasswd"
        assert sudoers.exists(), "sudo config for science user not found"

    def test_sudoers_content(self, etc: Path):
        """Sudoers file should grant passwordless sudo to science."""
        sudoers = etc / "sudoers.d" / "010_science-nopasswd"
        content = sudoers.read_text()
        assert "science ALL=(ALL) NOPASSWD: ALL" in content, "Incorrect sudoers configuration"

    def test_sudoers_permissions(self, etc: Path):
        """Sudoers file should be 0440 like every other sudoers.d entry."""
        sudoers = etc / "sudoers.d" / "010_science-nopasswd"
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
