"""List every file the image opens during boot, login, the desktop and JupyterLab.

    python3 -m boot.trace_files ROOTFS OUTPUT

Boots a reflink copy of ROOTFS (fanotify can't see opens on overlayfs) and
records opens with fatrace. OUTPUT gets one guest path per line. Use it after
an upstream update to see which config files the system actually reads, then
compare with what our stages manage (docs/building.md, "Customizing the image").
The greeter runs without LightDM, so only its keyboard setup is covered.
Needs root, fatrace and a scratch directory on the same filesystem as ROOTFS.
"""
import re
import subprocess
import sys
import time
from pathlib import Path

from boot.guest import Guest
from boot.test_desktop import HEADLESS, wait_for

USER = "science"


def main(rootfs: Path, output: Path) -> None:
    guest = Guest(rootfs, rootfs.parent / ".trace-files", copy=True)
    guest.prepare()     # copy before tracing starts, or it floods the trace
    log = rootfs.parent / ".trace-files.log"   # same filesystem fatrace watches
    trace = subprocess.Popen(["fatrace", "-f", "O", "-o", str(log)],
                             stderr=subprocess.DEVNULL)
    try:
        time.sleep(1)
        state = guest.start()
        print("boot:", state)
        if state not in ("running", "degraded"):
            sys.exit(f"guest did not boot: {state!r}")
        guest.run(f"loginctl enable-linger {USER}")
        guest.run("locale; date", user=USER)
        guest.run(f"{HEADLESS} setsid -f dbus-run-session -- /usr/bin/labwc-pi "
                  "> /tmp/session.log 2>&1", user=USER)
        guest.run(f"{HEADLESS} XDG_RUNTIME_DIR=/tmp/grt setsid -f sh -c 'mkdir -p -m 700 "
                  "/tmp/grt; exec labwc -C /etc/xdg/labwc-greeter -s /usr/sbin/pi-greeter' "
                  "> /tmp/greeter.log 2>&1")
        guest.run("cd ~ && setsid -f jupyter-lab --no-browser --port=8888 "
                  "--IdentityProvider.token=x > /tmp/jupyter.log 2>&1", user=USER)
        desktop = bool(wait_for(lambda: {"wf-panel-pi", "pcmanfm-pi"}
                                         <= guest.processes(USER).keys(), timeout=90))
        jupyter = bool(wait_for(lambda: guest.run(
            "curl -sf localhost:8888/api", check=False).returncode == 0, timeout=90))
        print("desktop:", desktop, "jupyter:", jupyter)
        time.sleep(15)
    finally:
        trace.terminate()
        trace.wait()
        guest.stop()

    prefix = f"{guest.root}/"
    paths = set()
    for line in log.read_text(errors="replace").splitlines():
        m = re.match(r"(\S*)\(\d+\): [A-Z+]*O[A-Z+]*\s+(.*)$", line)
        if m and m.group(2).startswith(prefix):
            paths.add("/" + m.group(2)[len(prefix):])
    log.unlink()
    output.write_text("\n".join(sorted(paths)) + "\n")
    print(f"{len(paths)} files -> {output}")
    if not (desktop and jupyter):
        sys.exit("desktop or JupyterLab did not start; the trace is incomplete")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
