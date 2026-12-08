"""Canadian, not British: what a logged-in user actually gets.

Static config files can be right while the running system ignores them, so
these tests ask the booted system: the login environment, systemd's view, glibc
locale data, and the environment the desktop session really runs with.
"""
import pytest


def login_env(guest, user):
    out = guest.run("env", user=user).stdout
    return dict(line.split("=", 1) for line in out.splitlines() if "=" in line)


def test_login_lang(guest, user):
    env = login_env(guest, user)
    assert env.get("LANG") == "en_CA.UTF-8", f"LANG={env.get('LANG')!r}"
    british = {k: v for k, v in env.items() if k.startswith(("LC_", "LANG")) and "en_GB" in v}
    assert not british, f"British locale vars in login env: {british}"


def test_locale_resolves(guest, user):
    """Every LC_* category resolves to en_CA (locale data actually generated)."""
    res = guest.run("locale 2>&1", user=user)
    assert "Cannot set" not in res.stdout, res.stdout
    for line in res.stdout.splitlines():
        if line.startswith("LC_") and not line.startswith("LC_ALL"):
            assert "en_CA.UTF-8" in line, line


@pytest.mark.parametrize("keyword,expected,british", [
    ("currency_symbol", "$", "£"),
    ("height", "279", "297"),          # LC_PAPER: letter, not A4
])
def test_locale_data_is_canadian(guest, user, keyword, expected, british):
    out = guest.run(f"locale -k {keyword}", user=user).stdout
    value = out.strip().split("=", 1)[1].strip('"')
    assert value == expected, f"{keyword}={value!r} (British would be {british!r})"


def test_date_format_not_british(guest, user):
    """en_GB prints 07/12/26; en_CA uses ISO 2026-12-07."""
    out = guest.run("date -d 2026-12-07 +%x", user=user).stdout.strip()
    assert out != "07/12/26", f"British date format: {out}"
    assert out == "2026-12-07", f"unexpected en_CA date format: {out}"


def test_timezone(guest, user):
    assert guest.run("date -d 2026-01-15 +%Z", user=user).stdout.strip() == "EST"
    assert guest.run("date -d 2026-07-15 +%Z", user=user).stdout.strip() == "EDT"


def test_systemd_localed(guest):
    """What localectl/systemd-localed report (used by some desktop components)."""
    out = guest.run("localectl status").stdout
    assert "LANG=en_CA.UTF-8" in out, out
    assert "X11 Layout: us" in out, out
    assert "X11 Model: pc104" in out, out


def test_timedatectl(guest):
    out = guest.run("timedatectl show -p Timezone --value").stdout.strip()
    assert out == "America/Toronto"


def test_words_dictionary_canadian(guest):
    target = guest.run("readlink -f /usr/share/dict/words").stdout.strip()
    assert target.endswith("canadian-english"), target
