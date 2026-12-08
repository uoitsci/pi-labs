#!/bin/bash -e
# otsci/02-jupyter (on the build host): our jupyter-lab launcher (repairs
# notebooks a power cut left half-saved, pulls the labs, then starts
# JupyterLab), its menu and login autostart entries, and a 30 s autosave.
# Installed after pip (01-run-chroot.sh), which would otherwise overwrite the
# launcher.
. "${OS_DIR}/lib/conf.sh"

install_tree files
