#!/bin/bash -e
# otsci/02-jupyter (on the build host): our jupyter-lab launcher, which pulls the
# lab notebooks (uoitsci/pi-notebooks) before starting JupyterLab. Installed
# after pip (01-run-chroot.sh), which would otherwise overwrite it.
. "${OS_DIR}/lib/conf.sh"

install_tree files
