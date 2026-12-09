"""The labwc desktop session starts and runs with Canadian settings.

Starts the real session command (labwc-pi, as LightDM would) on wlroots'
headless backend, then checks the panel and desktop came up, what
environment they run with, and saves a screenshot to the artifacts dir.
Also starts the login greeter's labwc config to check its keyboard layout.
"""
import shutil
import time

import pytest

HEADLESS = ("WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_LIBINPUT_NO_DEVICES=1 "
            "WLR_HEADLESS_OUTPUTS=1")


def wait_for(fn, timeout=30, step=1):
    deadline = time.time() + timeout
    while time.time() < deadline:
        value = fn()
        if value:
            return value
        time.sleep(step)
    return fn()


@pytest.fixture(scope="module")
def desktop(guest, user):
    guest.run(f"{HEADLESS} setsid -f dbus-run-session -- /usr/bin/labwc-pi "
              f"> /tmp/labwc-session.log 2>&1", user=user)
    procs = wait_for(lambda: (p := guest.processes(user)) and
                     {"wf-panel-pi", "pcmanfm-pi"} <= p.keys() and p, timeout=45)
    time.sleep(5)  # let the panel and wallpaper draw
    yield procs or guest.processes(user)
    guest.run(f"pkill -u {user} labwc", check=False)


def test_session_components_running(desktop, guest, user):
    missing = {"labwc", "wf-panel-pi", "pcmanfm-pi"} - desktop.keys()
    log = guest.run("cat /tmp/labwc-session.log", user=user).stdout[-3000:]
    assert not missing, f"not running: {missing}\nsession log:\n{log}"


def test_session_environment(desktop, guest):
    """The panel inherits the session env: locale and keyboard must be Canadian/US,
    and lgpio's working directory (/etc/environment) must reach the session."""
    env = guest.environ(desktop["wf-panel-pi"])
    assert env.get("LANG") == "en_CA.UTF-8", env.get("LANG")
    assert env.get("LG_WD") == "/tmp", env.get("LG_WD")
    assert env.get("XKB_DEFAULT_LAYOUT") == "us", env.get("XKB_DEFAULT_LAYOUT")
    assert env.get("XKB_DEFAULT_MODEL") == "pc104", env.get("XKB_DEFAULT_MODEL")


def test_no_admin_prompt_at_login(desktop, guest):
    """Nothing in the session should ask PackageKit (and so polkit) for updates."""
    since = guest.run("systemctl show packagekit.service -p ActiveEnterTimestampMonotonic --value").stdout.strip()
    assert since in ("", "0"), "packagekit was activated during the desktop session"


def test_jupyterlab_opens_at_login(desktop, guest, user, browser):
    """otsci-jupyterlab.desktop autostarts JupyterLab, which opens the browser."""
    assert wait_for(lambda: browser.pid(guest, user), timeout=120), guest.processes(user)
    assert "jupyter-lab" in " ".join(
        guest.run(f"ps -o args= -u {user}").stdout.splitlines()), guest.processes(user)


# Lab Pis have 2 GB. The host running these tests has more, and browsers size
# their caches to it, so this is a regression guard (an upstream extension or
# service creeping in), not a proof the session fits; measured ~1.1 GB with
# Firefox (pi-gen).
MEMORY_BUDGET_MB = 1400


def test_session_memory_budget(desktop, guest, user, artifacts, browser):
    assert wait_for(lambda: browser.pid(guest, user), timeout=120), "browser did not start"
    time.sleep(20)
    out = guest.run(r"""for p in /proc/[0-9]*; do
        pss=$(awk '/^Pss:/{print $2}' $p/smaps_rollup 2>/dev/null)
        [ -n "$pss" ] && echo "$pss $(cat $p/comm)"; done""").stdout
    per = {}
    for line in out.splitlines():
        kb, _, name = line.partition(" ")
        per[name] = per.get(name, 0) + int(kb) // 1024
    total = sum(per.values())
    top = sorted(per.items(), key=lambda kv: -kv[1])[:15]
    (artifacts / "session-memory.txt").write_text(
        f"{browser.name}: total PSS {total} MB\n" + "\n".join(f"{mb:5d} {n}" for n, mb in top) + "\n")
    assert total < MEMORY_BUDGET_MB, f"session uses {total} MB: {top}"


def test_screenshot(desktop, guest, user, artifacts):
    time.sleep(15)   # let JupyterLab finish loading in the browser
    # Not /tmp: that's a tmpfs in the guest, invisible from the host
    res = guest.run(f"WAYLAND_DISPLAY=wayland-0 grim /home/{user}/desktop.png", user=user)
    assert res.returncode == 0, res.stderr
    shutil.copy(guest.path(f"/home/{user}/desktop.png"), artifacts / "desktop.png")


def test_greeter_keyboard(guest):
    """The login screen's labwc gets its own environment file: must not be gb."""
    guest.run(f"{HEADLESS} XDG_RUNTIME_DIR=/tmp/greeter-rt setsid -f sh -c "
              "'mkdir -p -m 700 /tmp/greeter-rt; "
              "exec labwc -C /etc/xdg/labwc-greeter -s \"sleep 120\"' "
              "> /tmp/greeter.log 2>&1")
    pid = wait_for(lambda: guest.run("pgrep -x -f 'sleep 120'").stdout.split(), timeout=20)
    assert pid, guest.run("cat /tmp/greeter.log").stdout
    env = guest.environ(int(pid[0]))
    guest.run("pkill -f 'labwc -C /etc/xdg/labwc-greeter'", check=False)
    assert env.get("XKB_DEFAULT_LAYOUT") == "us", f"greeter layout {env.get('XKB_DEFAULT_LAYOUT')!r}"
    assert env.get("XKB_DEFAULT_MODEL") == "pc104", f"greeter model {env.get('XKB_DEFAULT_MODEL')!r}"
