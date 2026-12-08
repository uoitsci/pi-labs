#!/bin/bash -e
# otsci/02-jupyter (in the image): JupyterLab, lab libraries, ARM assembly kernel.

# Into /usr/local. --ignore-installed: pip cannot uninstall Debian-owned packages
# (no RECORD file, e.g. typing_extensions), so newer versions go alongside them.
export PIP_CACHE_DIR=/var/cache/pip
pip3 install --break-system-packages --ignore-installed \
    --find-links /var/cache/wheels \
    adafruit-circuitpython-ht16k33 \
    adafruit-blinka \
    adafruit-platformdetect \
    jupyterlab \
    arm-jupyter-kernel \
    nbgitpuller

python3 -m arm_kernel.install

# The jupyterlab wheel ships its own menu entry (in a terminal, in both the
# Programming and Education menus); ours in files/ replaces it
rm -f /usr/local/share/applications/jupyterlab.desktop
