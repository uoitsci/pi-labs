#!/bin/bash -e
# otsci/03-session (in the image): move Raspberry Pi's Firefox launcher aside so
# files/usr/bin/firefox can wrap it (survives firefox package upgrades).
dpkg-divert --local --rename --divert /usr/bin/firefox.real --add /usr/bin/firefox
