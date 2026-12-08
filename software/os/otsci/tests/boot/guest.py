"""Boot a built rootfs under systemd-nspawn and run commands inside it.

The rootfs is never modified: nspawn mounts it as the lower layer of an
overlay whose upper directory is a scratch dir (removed on stop).

Runs on arm64 natively; on other hosts it needs qemu-user binfmt (slow).
Needs root, systemd-nspawn and nsenter.
"""
from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import time
from pathlib import Path

# Units that cannot work in a container (no SD card, no swap device, no Pi
# hardware). Masked in the overlay so the boot reflects everything else.
MASKED_UNITS = [
    "rpi-setup-loop@var-swap.service",
    "systemd-growfs-root.service",
    "rpi-resize.service",
    "rpi-resize-swap-file.service",
    "systemd-zram-setup@zram0.service",
    "ModemManager.service",
    "rpi-eeprom-update.service",      # reads the Pi's bootloader via firmware
    "nftables.service",               # no CAP_NET_ADMIN on the shared host network
    "userconfig.service",             # first-boot rename dialog needs /dev/tty8
]


class Guest:
    def __init__(self, rootfs: Path, scratch: Path, first_boot: bool = True):
        self.rootfs = rootfs.resolve()
        self.scratch = scratch.resolve()
        self.upper = self.scratch / "upper"
        self.log = self.scratch / "nspawn.log"
        self.proc: subprocess.Popen | None = None
        self.pid: int | None = None
        # pi-gen's export resets machine-id to "uninitialized", so a flashed SD
        # card's first boot runs the first-boot units (SSH host keys etc.).
        # The work rootfs still has the build's ID: emulate the exported image.
        self.first_boot = first_boot

    # -- lifecycle -----------------------------------------------------------
    def start(self, timeout: int = 240) -> str:
        if self.scratch.exists():
            shutil.rmtree(self.scratch)
        (self.upper / "etc/systemd/system").mkdir(parents=True)
        # The unexported rootfs has ROOTDEV/BOOTDEV placeholders in fstab
        (self.upper / "etc/fstab").write_text("# emptied for boot test\n")
        for unit in MASKED_UNITS:
            (self.upper / "etc/systemd/system" / unit).symlink_to("/dev/null")
        if self.first_boot:
            (self.upper / "etc/machine-id").write_text("uninitialized\n")

        cmd = [
            "systemd-nspawn", "--quiet", "--boot",
            "--directory", str(self.rootfs),
            "--overlay", f"{self.rootfs}:{self.upper}:/",
            "--register=no", "--keep-unit", "--console=passive",
            "--timezone=off",            # use the image's own /etc/localtime
            "--resolv-conf=bind-host",   # network for nbgitpuller etc.
            "--machine=otsci-boot-test",
        ]
        self.proc = subprocess.Popen(cmd, stdout=open(self.log, "w"), stderr=subprocess.STDOUT)
        self.pid = self._find_init()
        # Block until boot finishes (running / degraded / maintenance)
        res = self.run("systemctl is-system-running --wait", timeout=timeout)
        return res.stdout.strip()

    def stop(self):
        if self.proc and self.proc.poll() is None:
            if self.pid:
                self.run("systemctl poweroff", check=False, timeout=30)
            try:
                self.proc.wait(60)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        if self.scratch.exists():
            shutil.rmtree(self.scratch, ignore_errors=True)

    def _find_init(self, timeout: int = 30) -> int:
        """The guest's systemd is the direct child of systemd-nspawn."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(f"systemd-nspawn exited:\n{self.log.read_text()}")
            children = Path(f"/proc/{self.proc.pid}/task/{self.proc.pid}/children")
            for pid in children.read_text().split():
                if Path(f"/proc/{pid}/comm").read_text().strip() == "systemd":
                    return int(pid)
            time.sleep(0.5)
        raise RuntimeError("guest systemd did not start")

    # -- commands ------------------------------------------------------------
    def run(self, cmd: str, user: str | None = None, check: bool = False,
            timeout: int = 120) -> subprocess.CompletedProcess:
        """Run a shell command in the guest.

        With user=..., runs through `su -l`, i.e. a full PAM login session
        (pam_env reads /etc/default/locale, logind creates XDG_RUNTIME_DIR),
        which is what a desktop or SSH login gets. It is started by the guest's
        systemd (systemd-run) so logind can place it in a session scope;
        processes entered with nsenter alone live outside the guest's cgroups.
        """
        if user:
            inner = ["systemd-run", "--quiet", "--wait", "--pipe", "--collect",
                     "--service-type=exec", "su", "-l", user, "-c", cmd]
        else:
            inner = ["sh", "-c", cmd]
        full = ["nsenter", "-t", str(self.pid), "-a", "--"] + inner
        return subprocess.run(full, capture_output=True, text=True,
                              timeout=timeout, check=check)

    def path(self, guest_path: str) -> Path:
        """Host path of a file in the guest (written files land in the upper dir)."""
        rel = guest_path.lstrip("/")
        upper = self.upper / rel
        return upper if upper.exists() else self.rootfs / rel

    def processes(self, user: str) -> dict[str, int]:
        """name -> pid for the user's processes in the guest."""
        out = self.run(f"ps -u {shlex.quote(user)} -o pid=,comm=").stdout
        procs = {}
        for line in out.splitlines():
            pid, _, comm = line.strip().partition(" ")
            procs.setdefault(comm.strip(), int(pid))
        return procs

    def environ(self, pid: int) -> dict[str, str]:
        raw = self.run(f"cat /proc/{pid}/environ").stdout
        return dict(kv.split("=", 1) for kv in raw.split("\0") if "=" in kv)
