# Changelog

## 0.1.1 — Community preview, 14 December 2026

- Added `--recommended` preset (`wallpaper`, `brightness`, `graphics`, `widget`) for one-command preview and setup of the safe everyday desktop tweaks.
- Added the verified 88 °C `thermald` emergency backstop (`configs/thermal-conf.xml`) to the `power` module when no `/etc/thermald/thermal-conf.xml` is already present, with clean rollback.

## 0.1.0 — Community preview, 12 December 2026

- Added the 11-inch Mid-2012 hardware report and a reproducible, privacy-filtered diagnostic tool.
- Added optional internal backlight, wallpaper, Intel video, wireless and status widget support.
- Added experimental i7 power profiles and optional fan management.
- Added an undo journal, simulated machines, a test suite and local discussion drafts.

The reference machine was inspected in place. The portable installer still needs an independent physical installation test. This community project is unaffiliated with Apple or Omarchy. It builds on the owner's configuration and uses the installed [Omarchy](https://github.com/omacom/omarchy) utilities and plugin interfaces. No driver packages, operating system image or vendor firmware are distributed.
