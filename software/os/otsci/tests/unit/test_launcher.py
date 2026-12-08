"""Power-cut recovery in the jupyter-lab launcher (otsci/02-jupyter).

jupyter_server saves a notebook by copying it to ".~<name>", rewriting <name>
in place, then deleting the copy. Power lost mid-save leaves a truncated
<name> next to an intact backup; the launcher repairs that at the next login.
The real jupyter_server sequence is exercised in boot/test_power_cut.py.
"""
import json
import os
import sys
import time
import importlib.util
from importlib.machinery import SourceFileLoader
from pathlib import Path

import pytest

# Don't leave a __pycache__ next to the launcher: install_tree would ship it
sys.dont_write_bytecode = True
LAUNCHER = Path(__file__).resolve().parents[2] / "02-jupyter/files/usr/local/bin/jupyter-lab"
_spec = importlib.util.spec_from_loader("otsci_launcher", SourceFileLoader("otsci_launcher", str(LAUNCHER)))
launcher = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(launcher)
GOOD = json.dumps({"cells": [], "metadata": {}, "nbformat": 4, "nbformat_minor": 5})
OLD = time.time() - 3600


def backup(path: Path, text: str, mtime=OLD) -> Path:
    b = path.with_name(".~" + path.name)
    b.write_text(text)
    os.utime(b, (mtime, mtime))
    return b


def recover(root):
    return launcher.recover_notebooks(str(root), log=lambda *_: None)


def test_truncated_notebook_restored(tmp_path):
    nb = tmp_path / "Lab 03.ipynb"
    nb.write_text(GOOD[:20])                       # cut off mid-write
    b = backup(nb, GOOD)
    assert recover(tmp_path) == [str(nb)]
    assert json.loads(nb.read_text())["nbformat"] == 4
    assert not b.exists()
    broken = list(tmp_path.glob("Lab 03-broken-*.ipynb"))
    assert len(broken) == 1 and broken[0].read_text() == GOOD[:20]


@pytest.mark.parametrize("state", ["missing", "empty"])
def test_missing_or_empty_target_restored(tmp_path, state):
    f = tmp_path / "notes.py"
    if state == "empty":
        f.write_text("")
    backup(f, "print('hi')\n")
    assert recover(tmp_path) == [str(f)]
    assert f.read_text() == "print('hi')\n"


def test_finished_save_drops_backup(tmp_path):
    nb = tmp_path / "a.ipynb"
    nb.write_text(GOOD)
    b = backup(nb, GOOD)
    assert recover(tmp_path) == []
    assert not b.exists() and nb.read_text() == GOOD


def test_recent_backup_left_alone(tmp_path):
    """A save in progress (maybe on another Pi) must not be interfered with."""
    nb = tmp_path / "a.ipynb"
    nb.write_text(GOOD[:10])
    b = backup(nb, GOOD, mtime=time.time())
    assert recover(tmp_path) == []
    assert b.exists() and nb.read_text() == GOOD[:10]


def test_other_file_types_not_guessed(tmp_path):
    f = tmp_path / "data.csv"
    f.write_text("a,b\n1,")                        # can't tell if this is truncated
    b = backup(f, "a,b\n1,2\n")
    assert recover(tmp_path) == []
    assert b.exists() and f.read_text() == "a,b\n1,"


def test_hidden_dirs_skipped_and_nested_found(tmp_path):
    (tmp_path / ".local").mkdir()
    hidden = tmp_path / ".local" / "x.ipynb"
    backup(hidden, GOOD)
    nested = tmp_path / "pi-notebooks" / "Labs" / "Lab 05.ipynb"
    nested.parent.mkdir(parents=True)
    backup(nested, GOOD)
    assert recover(tmp_path) == [str(nested)]
    assert not hidden.exists()
