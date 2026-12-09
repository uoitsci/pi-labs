"""JupyterLab launches, pulls the labs, and the labs can run.

Uses the real /usr/local/bin/jupyter-lab wrapper as the student would, which
pulls https://github.com/uoitsci/pi-notebooks (needs network).
Labs that need Pi hardware (GPIO/I2C) are checked for kernel and imports only;
labs that don't are executed end to end.
"""
import json
import re
import time

import pytest

PORT = 8899          # 8888 is taken by the JupyterLab the desktop session autostarts
TOKEN = "otsci-boot-test"
# Labs that run without Pi hardware: execute every cell
EXECUTABLE_LABS = ["Lab 01 - About Python.ipynb", "Lab 10 - Assembly.ipynb"]


def api(guest, path):
    res = guest.run(f"curl -sf -H 'Authorization: token {TOKEN}' http://127.0.0.1:{PORT}{path}")
    return json.loads(res.stdout) if res.returncode == 0 and res.stdout else None


@pytest.fixture(scope="module")
def jupyter(guest, user):
    # A desktop session autostarts JupyterLab, which pulls the labs: two pulls
    # into the same repo at once would trip over git's lock.
    guest.run("for i in $(seq 90); do pgrep -u {0} -f gitpuller >/dev/null || break; "
              "sleep 1; done".format(user))
    guest.run(f"cd ~ && setsid -f jupyter-lab --no-browser --port={PORT} "
              f"--IdentityProvider.token={TOKEN} > /tmp/jupyter.log 2>&1", user=user)
    deadline = time.time() + 120
    status = None
    while time.time() < deadline and not status:
        status = api(guest, "/api/status")
        time.sleep(2)
    yield status
    guest.run(f"pkill -u {user} -f jupyter-lab", check=False)


@pytest.fixture(scope="module")
def labs(guest, user, jupyter):
    out = guest.run("cd ~/pi-notebooks/Labs && ls *.ipynb", user=user).stdout
    return [line for line in out.splitlines() if line.strip()]


def test_jupyterlab_starts(jupyter, guest, user):
    log = guest.run("tail -40 /tmp/jupyter.log", user=user).stdout
    assert jupyter, f"JupyterLab API not responding\n{log}"


def test_kernels_available(jupyter, guest):
    specs = api(guest, "/api/kernelspecs")
    assert specs and {"python3", "arm"} <= specs["kernelspecs"].keys(), specs


def test_labs_pulled(labs):
    """The wrapper's nbgitpuller step fetched the lab notebooks."""
    assert len(labs) >= 10, labs


def test_every_lab_has_kernel_and_imports(guest, user, labs):
    specs = set(api(guest, "/api/kernelspecs")["kernelspecs"])
    problems = []
    for lab in labs:
        nb = json.loads(guest.run(f"cat ~/pi-notebooks/Labs/{json.dumps(lab)}", user=user).stdout)
        kernel = nb["metadata"].get("kernelspec", {}).get("name")
        if kernel not in specs:
            problems.append(f"{lab}: kernel {kernel!r} not installed")
        if kernel != "python3":
            continue
        code = "\n".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code")
        modules = set(re.findall(r"^\s*(?:from|import)\s+([\w]+)", code, re.M))
        for mod in sorted(modules):
            # find_spec doesn't import, so hardware libraries don't need a Pi
            check = guest.run(f"python3 -c 'import importlib.util,sys; "
                              f"sys.exit(importlib.util.find_spec(\"{mod}\") is None)'", user=user)
            if check.returncode:
                problems.append(f"{lab}: cannot find module {mod!r}")
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("lab", EXECUTABLE_LABS)
def test_lab_executes(guest, user, labs, lab):
    assert lab in labs
    res = guest.run(
        f"cd ~/pi-notebooks/Labs && jupyter nbconvert --to notebook --execute "
        f"--ExecutePreprocessor.timeout=120 --output /tmp/executed.ipynb {json.dumps(lab)}",
        user=user, timeout=300)
    assert res.returncode == 0, res.stderr[-3000:]
    # The ARM kernel reports an assembler or emulator error as an ordinary
    # output ("<p>Error: ...</p>") with status ok, so nbconvert can't see it
    executed = json.loads(guest.run("cat /tmp/executed.ipynb", user=user).stdout)
    errors = [html for cell in executed["cells"] for out in cell.get("outputs", [])
              for html in ["".join(out.get("data", {}).get("text/html", ""))]
              if html.lstrip().startswith("<p>Error:")]
    assert not errors, errors[:3]
