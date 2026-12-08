"""Static localization audit: en_CA / America/Toronto / US pc104, nothing British.

Raspberry Pi OS defaults to en_GB and a UK keyboard, and several components
keep their own copy of those settings (e.g. the login greeter's labwc
environment). These tests look at every place we know of; the boot tests
check what the running system actually uses.
"""
import re
from pathlib import Path

import pytest


def read_kv(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip().removeprefix("export ").strip()] = v.strip().strip('"\'')
    return out


def test_default_locale(etc: Path):
    assert read_kv(etc / "default" / "locale").get("LANG") == "en_CA.UTF-8"


def test_locale_generated(etc: Path, rootfs: Path):
    enabled = [l.split()[0] for l in (etc / "locale.gen").read_text().splitlines()
               if l.strip() and not l.startswith("#")]
    assert "en_CA.UTF-8" in enabled
    assert "en_GB.UTF-8" not in enabled
    archive = rootfs / "usr" / "lib" / "locale" / "locale-archive"
    assert b"en_CA.utf8" in archive.read_bytes(), "en_CA not compiled into locale-archive"


def test_timezone(etc: Path):
    assert (etc / "timezone").read_text().strip() == "America/Toronto"
    assert str((etc / "localtime").readlink()).endswith("zoneinfo/America/Toronto")


def test_console_keyboard(etc: Path):
    kb = read_kv(etc / "default" / "keyboard")
    assert kb.get("XKBLAYOUT") == "us", kb
    assert kb.get("XKBMODEL") == "pc104", kb


def labwc_env_files(etc: Path):
    return sorted((etc / "xdg").glob("labwc*/environment"))


def test_labwc_env_files_found(etc: Path):
    names = {p.parent.name for p in labwc_env_files(etc)}
    assert {"labwc", "labwc-greeter"} <= names, names


@pytest.mark.parametrize("name", ["labwc", "labwc-greeter"])
def test_labwc_keyboard(etc: Path, name: str):
    """Wayland ignores /etc/default/keyboard; each labwc config has its own XKB vars."""
    env = read_kv(etc / "xdg" / name / "environment")
    assert env.get("XKB_DEFAULT_LAYOUT") == "us", f"{name}: {env.get('XKB_DEFAULT_LAYOUT')!r}"
    assert env.get("XKB_DEFAULT_MODEL") == "pc104", f"{name}: {env.get('XKB_DEFAULT_MODEL')!r}"


# Files that set environment or locale for sessions/services
ENV_GLOBS = ["environment", "locale.conf", "default/*", "profile", "profile.d/*",
             "xdg/*/environment", "lightdm/*.conf", "security/pam_env.conf"]
BRITISH = re.compile(r"en_GB|XKB_DEFAULT_LAYOUT=gb\b|XKBLAYOUT=\"?gb\b|xkb_layout\s*=?\s*(gb|uk)\b")


def test_nothing_british_in_env_files(etc: Path):
    hits = []
    for pattern in ENV_GLOBS:
        for path in etc.glob(pattern):
            if not path.is_file():
                continue
            for n, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
                if not line.lstrip().startswith("#") and BRITISH.search(line):
                    hits.append(f"{path.relative_to(etc.parent)}:{n}: {line.strip()}")
    assert not hits, "British settings:\n" + "\n".join(hits)


def test_spelling_dictionaries(rootfs: Path):
    hunspell = rootfs / "usr" / "share" / "hunspell"
    assert (hunspell / "en_CA.dic").exists(), "hunspell-en-ca missing"
    assert not (hunspell / "en_GB.dic").exists(), "hunspell-en-gb still installed"


def test_per_user_labwc_keyboard(rootfs: Path):
    """raspi-config writes ~/.config/labwc/environment (pc105), which overrides /etc/xdg."""
    files = list(rootfs.glob("home/*/.config/labwc/environment")) + \
        list(rootfs.glob("etc/skel/.config/labwc/environment"))
    bad = {}
    for path in files:
        env = read_kv(path)
        if env.get("XKB_DEFAULT_MODEL", "pc104") != "pc104" or env.get("XKB_DEFAULT_LAYOUT", "us") != "us":
            bad[str(path.relative_to(rootfs))] = (env.get("XKB_DEFAULT_MODEL"), env.get("XKB_DEFAULT_LAYOUT"))
    assert not bad, bad
