#!/bin/bash -e
# otsci/03-session (in the image): log the PMIC power-off reason at each boot
systemctl enable otsci-power-reason.service
