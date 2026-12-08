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
    # /etc/localtime is the source of truth; Trixie's tzdata no longer writes
    # /etc/timezone (pi-gen still does)
    timezone = etc / "timezone"
    if timezone.exists():
        assert timezone.read_text().strip() == "America/Toronto"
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
# Upstream defaults that must not survive anywhere a program reads its settings.
# A trace of every file opened during boot, login, the desktop and JupyterLab
# showed the config read at runtime lives in these trees, so scanning all of
# them catches a new upstream file without anyone having to list it here.
BRITISH = re.compile(
    r"\ben_GB\b|\ben-GB\b|Europe/London|\bpc105\b|\bwbritish\b|british-english"
    r"|sunrise\.jpg"
    r"|XKB\w*LAYOUT\s*=\s*\"?gb\b|xkb_layout\s*=?\s*\"?(gb|uk)\b")
CONFIG_TREES = ["etc", "home/*/.config", "boot/firmware"]
COMMENT = re.compile(r"\s*(#|;|//|<!--|\*)")
TRANSLATION = re.compile(r"\[en_GB\]\s*=")      # Name[en_GB]=... in .desktop files
SKIP_DIRS = {"ssl", "ca-certificates", "ghostscript", "ImageMagick-7"}


def _config_files(rootfs: Path):
    for tree in CONFIG_TREES:
        for top in rootfs.glob(tree):
            for path in top.rglob("*"):
                if (path.is_symlink() or not path.is_file()
                        or SKIP_DIRS & set(path.relative_to(rootfs).parts)
                        or path.stat().st_size > 512 * 1024):
                    continue
                data = path.read_bytes()
                if b"\0" not in data[:4096]:
                    yield path, data.decode(errors="replace")


def test_nothing_british_in_config(rootfs: Path):
    hits = []
    for path, text in _config_files(rootfs):
        for n, line in enumerate(text.splitlines(), 1):
            if (BRITISH.search(line) and not COMMENT.match(line)
                    and not TRANSLATION.search(line)):
                hits.append(f"{path.relative_to(rootfs)}:{n}: {line.strip()[:120]}")
    assert not hits, "British/stock settings:\n" + "\n".join(hits)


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
