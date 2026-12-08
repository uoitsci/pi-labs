"""Pull the plug mid-session, boot again, and check the student gets back in.

Students' Pis switch themselves off when a circuit shorts, and they rarely
log out. Before the cut, the session is running (desktop, autostarted
JupyterLab, the browser), a notebook has been saved, a workspace stored, and a
real jupyter_server save is half-way through writing a notebook. The home
starts "dirty" like a real student's: legacy Firefox and Chromium profiles
with locks from another Pi, a real ~/.cache, a stale Jupyter runtime file.

What can't be tested here: the layout JupyterLab shows in the browser (no
browser automation; the test checks the workspace survives on the server),
and a real power loss on the hardware (the physical harness, later).
"""
import json
import time
from pathlib import Path

import pytest

from .guest import Guest
from .test_desktop import HEADLESS, wait_for

UID = 1000
RUN = f"/run/user/{UID}"
# Like a real lab notebook it names its kernel; without one JupyterLab asks
# which to use and starts no kernel until someone answers.
NOTEBOOK = {"cells": [{"cell_type": "markdown", "metadata": {}, "source": "saved before the cut"}],
            "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3 (ipykernel)",
                                        "language": "python"}},
            "nbformat": 4, "nbformat_minor": 5}
BEFORE = {"cells": [], "metadata": {"otsci": "last complete save"}, "nbformat": 4, "nbformat_minor": 5}
# JupyterLab's saved layout with power-cut.ipynb open: after the cut, the
# autostarted JupyterLab must reopen it (and start its kernel) by itself.
WORKSPACE = {"data": {
    "layout-restorer:data": {"main": {"dock": {"type": "tab-area", "currentIndex": 0,
                                               "widgets": ["notebook:power-cut.ipynb"]},
                                      "current": "notebook:power-cut.ipynb"}},
    "notebook:power-cut.ipynb": {"data": {"path": "power-cut.ipynb", "factory": "Notebook"}},
    "otsci-marker": {"open": "power-cut.ipynb"}},
    "metadata": {"id": "default"}}

DIRTY_HOME = r"""
for d in ~/.mozilla/firefox ~/.config/mozilla/firefox; do
    mkdir -p $d/old.default
    printf '[Profile0]\nName=default\nIsRelative=1\nPath=old.default\nDefault=1\n' > $d/profiles.ini
    ln -sfn 10.9.9.9:+4242 $d/old.default/lock          # left by a Pi that lost power
done
mkdir -p ~/.config/chromium && ln -sfn otsci-other-4242 ~/.config/chromium/SingletonLock
mkdir -p ~/.cache/otsci-old && echo keep > ~/.cache/otsci-old/file
mkdir -p ~/.local/share/jupyter/runtime
echo '{"pid": 4242, "port": 8888, "url": "http://localhost:8888/", "root_dir": "'$HOME'", "token": "stale"}' \
    > ~/.local/share/jupyter/runtime/jpserver-4242.json
python3 -c 'import json,sys; json.dump(json.loads(sys.argv[1]), open("mid-save.ipynb","w"))' '%s'
""" % json.dumps(BEFORE)

# Starts a real jupyter_server save of mid-save.ipynb and stops half-way, as a
# power cut during autosave would: the backup is written, the file half-done.
MID_SAVE = r"""
import json, os, time
from jupyter_server.services.contents.fileio import atomic_writing
new = json.dumps({"cells": [], "metadata": {"otsci": "x" * 200000}, "nbformat": 4, "nbformat_minor": 5})
with atomic_writing(os.path.expanduser("~/mid-save.ipynb")) as f:
    f.write(new[: len(new) // 2]); f.flush(); os.fsync(f.fileno())
    open("/tmp/mid-save-started", "w").close()
    time.sleep(3600)
"""


def start_session(g, user):
    g.run(f"{HEADLESS} setsid -f dbus-run-session -- /usr/bin/labwc-pi "
          "> /tmp/labwc-session.log 2>&1", user=user)


def jupyter_server(g):
    """(port, token) of the JupyterLab the session autostarted, once it answers."""
    names = g.run(f"ls {RUN}/jupyter 2>/dev/null").stdout.split()
    for name in (n for n in names if n.startswith("jpserver-") and n.endswith(".json")):
        try:
            info = json.loads(g.run(f"cat {RUN}/jupyter/{name}").stdout)
        except ValueError:
            continue
        ok = g.run(f"curl -sf -H 'Authorization: token {info['token']}' "
                   f"http://127.0.0.1:{info['port']}/api/status").returncode == 0
        if ok:
            return info["port"], info["token"]
    return None


def api(g, server, method, path, body=None):
    port, token = server
    data = f"--data-binary {json.dumps(json.dumps(body))}" if body is not None else ""
    res = g.run(f"curl -sf -X {method} -H 'Authorization: token {token}' "
                f"-H 'Content-Type: application/json' {data} http://127.0.0.1:{port}{path}")
    assert res.returncode == 0, f"{method} {path} failed: {res.stderr}"
    return json.loads(res.stdout) if res.stdout.strip() else None


def notebook_sessions(g, server):
    return [x for x in api(g, server, "GET", "/api/sessions") if x["path"] == "power-cut.ipynb"]


@pytest.fixture(scope="module")
def cut(request, user, browser):
    rootfs = request.config.getoption("--boot-rootfs")
    if not rootfs:
        pytest.skip("no --boot-rootfs given")
    rootfs = Path(rootfs)
    g = Guest(rootfs, rootfs.parent.parent / ".power-cut-test")
    try:
        g.start()
        g.run(f"loginctl enable-linger {user}", check=True)
        g.run(f"cd ~ && {DIRTY_HOME}", user=user, check=True)

        # --- an earlier session left a notebook open (saved layout on the home)
        g.run("cd ~ && setsid -f jupyter-lab --no-browser --port=8866 "
              "--IdentityProvider.token=seed > /tmp/seed.log 2>&1", user=user)
        seed = (8866, "seed")
        assert wait_for(lambda: g.run("curl -sf -H 'Authorization: token seed' "
                                      "http://127.0.0.1:8866/api/status").returncode == 0, 120)
        api(g, seed, "PUT", "/api/contents/power-cut.ipynb",
            {"type": "notebook", "format": "json", "content": NOTEBOOK})
        api(g, seed, "PUT", "/lab/api/workspaces/default", WORKSPACE)
        g.run(f"pkill -u {user} -f 'port=8866'; sleep 2")

        # --- the session before the cut: JupyterLab reopens that notebook
        start_session(g, user)
        server = wait_for(lambda: jupyter_server(g), timeout=180)
        assert server, "autostarted JupyterLab not responding before the cut:\n" + \
            g.run("cat /tmp/labwc-session.log", user=user).stdout[-2000:]
        g.run(f"cd ~ && setsid -f python3 -c '{MID_SAVE}' > /tmp/mid-save.log 2>&1", user=user)
        assert wait_for(lambda: g.run("test -e /tmp/mid-save-started").returncode == 0, 60), \
            g.run("cat /tmp/mid-save.log").stdout
        before = {"browser_started": bool(wait_for(lambda: browser.pid(g, user), 90)),
                  "notebook_open": bool(wait_for(lambda: notebook_sessions(g, server), 120))}

        # --- the cut, then the student plugs back in and logs in
        g.crash()
        time.sleep(16)        # the launcher leaves backups younger than 15 s alone
        g.state = g.start()
        g.run(f"loginctl enable-linger {user}", check=True)
        start_session(g, user)
        g.server = wait_for(lambda: jupyter_server(g), timeout=180)
        g.before = before
        yield g
    finally:
        g.stop()


def test_session_ran_before_cut(cut):
    assert cut.before["browser_started"], "JupyterLab did not open the browser before the cut"


def test_boots_cleanly_after_cut(cut):
    failed = cut.run("systemctl --failed --no-legend --plain").stdout.strip()
    assert cut.state == "running", f"{cut.state}: {failed}"


def test_jupyterlab_back_after_cut(cut, user):
    assert cut.server, "JupyterLab did not come back at login:\n" + \
        cut.run("cat /tmp/labwc-session.log", user=user).stdout[-2000:]


def test_saved_notebook_intact(cut, user):
    nb = json.loads(cut.run("cat ~/power-cut.ipynb", user=user).stdout)
    assert "".join(nb["cells"][0]["source"]) == "saved before the cut"   # stored as lines


def test_half_saved_notebook_repaired(cut, user):
    out = cut.run("cat ~/mid-save.ipynb; echo; ls -a ~ | grep -E 'mid-save'", user=user).stdout
    text, _, listing = out.partition("\n")
    assert json.loads(text)["metadata"] == {"otsci": "last complete save"}
    assert ".~mid-save.ipynb" not in listing
    assert any(n.startswith("mid-save-broken-") for n in listing.split()), listing


def test_workspace_survives(cut, user):
    ws = api(cut, cut.server, "GET", "/lab/api/workspaces/default")
    assert ws["data"].get("otsci-marker") == {"open": "power-cut.ipynb"}
    files = cut.run("ls ~/.jupyter/lab/workspaces", user=user).stdout
    assert "default" in files


def test_layout_restored_after_cut(cut):
    """The notebook open before the cut is open again: the browser restored the
    saved layout and JupyterLab started a kernel session for it."""
    assert cut.before["notebook_open"], "notebook was not open before the cut"
    sessions = wait_for(lambda: notebook_sessions(cut, cut.server), timeout=120)
    assert sessions, api(cut, cut.server, "GET", "/api/sessions")


def test_browser_starts_with_profile_in_ram(cut, user, browser):
    pid = wait_for(lambda: browser.pid(cut, user), 90)
    assert pid, f"{browser.name} did not start after the cut (stale profile lock?)"
    cmdline = cut.run(f"tr '\\0' ' ' < /proc/{pid}/cmdline").stdout
    assert browser.profile_arg(RUN) in cmdline, cmdline


def test_browser_creates_no_profile_on_home(cut, user, browser):
    out = cut.run(f"find {browser.home_profile_find} 2>/dev/null", user=user).stdout
    assert not out.strip(), f"profile written to the server home:\n{out}"


def test_cache_in_ram_and_old_cache_untouched(cut, user, browser):
    # The session's environment, as the autostarted JupyterLab got it (Chromium
    # overwrites its own /proc environ with process titles)
    pid = cut.processes(user)["jupyter-lab"]
    env = cut.run(f"tr '\\0' '\\n' < /proc/{pid}/environ").stdout.splitlines()
    assert f"XDG_CACHE_HOME={RUN}/cache" in env
    assert browser.pid(cut, user), f"{browser.name} not running"
    assert cut.run(f"test -e {browser.home_cache}", user=user).returncode != 0, \
        f"{browser.name} cache written to the server home"
    assert cut.run("cat ~/.cache/otsci-old/file", user=user).stdout.strip() == "keep"


def test_jupyter_runtime_in_ram(cut, user):
    assert cut.run(f"ls {RUN}/jupyter | grep -c '^jpserver-'").stdout.strip() != "0"
    new_on_home = cut.run("ls ~/.local/share/jupyter/runtime", user=user).stdout.split()
    assert new_on_home == ["jpserver-4242.json"], new_on_home


def test_jupyterlab_settings_applied(cut):
    """The server serves our system overrides (autosave, no news prompt)."""
    doc = api(cut, cut.server, "GET", "/lab/api/settings/@jupyterlab/docmanager-extension:plugin")
    # The server applies system overrides by rewriting the schema's defaults
    assert doc["schema"]["properties"]["autosaveInterval"]["default"] == 30
    note = api(cut, cut.server, "GET", "/lab/api/settings/@jupyterlab/apputils-extension:notification")
    assert note["schema"]["properties"]["fetchNews"]["default"] == "false"
