"""The image boots cleanly under systemd."""


def test_boot_completes(guest):
    """Boot reaches running; 'degraded' means some unit failed (see next test)."""
    assert guest.state in ("running", "degraded"), (
        f"system state {guest.state!r}\n"
        + guest.run("systemctl --failed --no-pager").stdout)


def test_no_failed_units(guest):
    failed = guest.run("systemctl --failed --no-legend --plain").stdout.split("\n")
    failed = [line.split()[0] for line in failed if line.strip()]
    details = "\n".join(guest.run(f"systemctl status --no-pager -n 15 {u}").stdout for u in failed)
    assert not failed, f"failed units: {failed}\n{details}"


def test_display_manager_enabled(guest):
    assert guest.run("readlink /etc/systemd/system/display-manager.service").stdout.strip() \
        .endswith("lightdm.service")
