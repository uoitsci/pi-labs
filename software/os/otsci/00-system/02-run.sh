#!/bin/bash -e
# otsci/00-system (on the build host): boot configuration and environment.
. "${OS_DIR}/lib/conf.sh"

# Show all kernel messages: no quiet/splash on the kernel command line or
# firmware rainbow splash
replace_line /boot/firmware/cmdline.txt ' quiet' ''
replace_line /boot/firmware/cmdline.txt ' splash' ''
# Students often plug the monitor in after power-on: force 1080p60 on HDMI 0
replace_line /boot/firmware/cmdline.txt '$' ' video=HDMI-A-1:1920x1080@60D'
echo "disable_splash=1" | append_once /boot/firmware/config.txt otsci

# lgpio needs a writable working directory (https://github.com/joan2937/lg/issues/12).
# bash.bashrc covers interactive shells, /etc/environment PAM sessions (Jupyter kernels).
echo "export LG_WD=/tmp" | append_once /etc/bash.bashrc otsci-lgpio
echo "LG_WD=/tmp" | append_once /etc/environment otsci-lgpio
