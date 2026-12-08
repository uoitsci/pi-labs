#!/bin/bash -e
# otsci/03-session (on the build host): make a power cut mid-session cheap.
# Students' Pis switch off when a circuit shorts, and they rarely log out.
# Anything left on the server home must survive that; anything per-session
# lives in RAM (/run/user/<uid>):
#   - browser profiles: files/usr/bin/firefox, files/etc/chromium.d
#   - caches: XDG_CACHE_HOME below
#   - Firefox policy (files/etc/firefox/policies): no first-run prompts on the
#     fresh profile; uBlock Origin blocked (~400 MB, and it rebuilt its filter
#     lists every login); no new-tab page (~115 MB process). Lab Pis have 2 GB.
#   - room for all that: files/etc/systemd/logind.conf.d
#   - why the Pi powered off, in the journal: otsci-power-reason.service
. "${OS_DIR}/lib/conf.sh"

install_tree files

# labwc expands ${VAR}; everything in the desktop session inherits this
append_once /etc/xdg/labwc/environment otsci-session <<'ENV'
XDG_CACHE_HOME=${XDG_RUNTIME_DIR}/cache
ENV
