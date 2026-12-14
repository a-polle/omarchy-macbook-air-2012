# Contributing

The best first contribution is a report of **what worked before changing anything**. Use the hardware report template. One machine per report helps us distinguish models. State which fixes you used and what happened after a reboot or a kernel update.

## Hardware reports

1. Run `./setup.sh --check` and `./setup.sh --verify` in your own Omarchy session.
2. Review `./setup.sh --report` and paste the relevant readings. Include installed memory, CPU, display size and whether the battery has been replaced.
3. Give concrete results for Wi-Fi, Bluetooth audio, the internal microphone, screen controls, trackpad, webcam, keyboard light, suspend and external monitors. Mark items you did not try.
4. For performance comparisons follow the [measurement protocol](docs/performance.md). Include failed results. Gaming data is welcome but unverified.
5. Remove usernames, precise locations, serial numbers, network names, addresses and personal files. Never attach your home folder, full logs or the install journal.

## Code changes

Prefer one hardware-specific improvement per pull request. Require a model check and any relevant PCI or sensor checks before changing a machine. Add a fixture for the working hardware and a refusal case. Include rollback, repeat install and failure tests. Keep reports free of raw command output.

Run `./tests/run.sh` with Bash, Python 3.11+, ShellCheck, Lua and util-linux installed. Tests use temporary trees and fake commands. They never apply the kit. On Omarchy, also run `omarchy plugin validate plugins/mba.status` and `omarchy agent look plugin plugins/mba.status`. Test a new profile on a spare matching machine before claiming physical support.

## Upstream

Check for existing work in [Omarchy](https://github.com/omacom/omarchy) before filing. Reproducible fixes with broad utility belong upstream. Local preferences belong in this project. Suggestions go to [Discussions](https://github.com/omacom/omarchy/discussions/categories/suggestions). Please follow the target project's current contribution instructions.

## Release criteria

Before calling a release stable, collect an independent clean install and removal on a spare 5,1, check a kernel update, confirm backlight recovery with real keys, and exercise suspend, power-source changes and fan handoff for any component labeled stable. Leave unverified components experimental. The current preview does not meet these physical release criteria.
