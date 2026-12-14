# Power and cooling for the i7 Air

**Experimental.** Start with stock firmware control. These options change system-wide behavior and require consent in the installer. The reference owner's scripts have been used on one machine. This portable rewrite has only been tested on simulated controls. No universal temperature, lifespan or battery benefit has been established.

## Power controller

`./setup.sh --dry-run power` previews the option. Installing `power` requires an i7-3667U on MacBookAir5,1, one Apple fan with the expected range, package sensors, a passive Intel CPU driver, Intel package power controls, the HD 4000 graphics controls and the expected mains sensor. Missing controls or another power manager can block installation. Leave them alone until the difference is understood.

| Mode | Long / short package limits | Max CPU | Max GPU | Turbo |
| --- | --- | --- | --- | --- |
| Saver | 6 / 9 W | 1.6 GHz | 650 MHz | Off |
| Balanced | 10 / 13 W | 3.2 GHz | 900 MHz | Allowed |
| Performance | 13 / 15 W | 3.2 GHz | 1,150 MHz | Allowed |
| Auto | Balanced plugged in, Saver unplugged | Follows source | Follows source | Follows source |

These are ceilings. The helper limits each request to the values recorded at its first run this boot. Firmware, thermal protection and kernel drivers can impose lower operating speeds. If a control rejects a value or readback disagrees the helper attempts to restore the previous settings and reports failure. See [Linux power capping](https://docs.kernel.org/power/powercap/powercap.html).

The reference owner chose a fixed Performance profile. The kit starts in Auto, with the lower Balanced ceiling on AC. It does not set disk writeback intervals, global sysctls, battery charge limits or a new CPU governor.

### What it installs

- A root-owned profile controller and `air2012-power` command, a systemd oneshot unit and a udev rule that reapplies the selected mode on mains changes. Boot and resume also trigger application.
- A module list for Intel package temperature, power clamping and RAPL, plus an 88 °C `thermald` backstop at `/etc/thermald/thermal-conf.xml` (installed only when no file is already there). On `MacBookAir5,1`, `x86_pkg_temp` ships with unset trip points so unconfigured `thermald` takes no action even at 91 °C; the backstop engages `intel_powerclamp` first and ACPI `Processor` throttling second, omitting `rapl_controller` so `thermald` does not reset PL1 caps on release. The controller checks that thermald is running and can read the relevant hardware.
- The power option temporarily masks power-profiles-daemon if present to avoid two managers writing limits. The normal desktop power selector may become unavailable while this option is installed. The uninstaller restores the recorded service state.
- A machine already using TLP, tuned, auto-cpufreq or the reference owner's controller should keep its existing policy. This preview will skip conflicting setups. It does not install TLP over the stock manager.

```bash
./setup.sh --install power
air2012-power status
sudo air2012-power balanced
sudo air2012-power auto
systemctl show air2012-power.service -p Result
```

The other accepted profiles are `saver` and `performance`. A named choice persists across charger changes until Auto is selected again. The status command shows the last applied profile. Use `./setup.sh --report` to inspect live limits. A finished oneshot unit normally appears inactive. Examine its result and the journal if no profile appears.

## Optional fan controller

The `cooling` component is independent of `power`. It requires the same i7 model, Apple SMC and CPU sensors, one 2,000–6,500 RPM fan, and firmware control on entry. It refuses an active, enabled or locally customized mbpfan service. Do not run two fan managers.

If mbpfan is missing, the installer offers the [AUR package](https://aur.archlinux.org/packages/mbpfan). Review its build recipe beforehand. The Omarchy AUR helper runs without a second interactive review. Decline the option if you don't want to build third-party software.

The service uses a private read-only mapping for the kit's configuration so it leaves the package's `/etc/mbpfan.conf` intact. The reference values are `low_temp=55`, `high_temp=68`, `max_temp=80` and a two-second polling interval. These are [mbpfan](https://github.com/dgraziotin/mbpfan) parameters, not guaranteed maximum CPU temperatures.

The service preflight waits for the sensors and checks that firmware owns the fan. A stop hook requests automatic mode and checks readback if the kit claimed the fan. On the current [Apple SMC kernel driver](https://github.com/torvalds/linux/blob/master/drivers/hwmon/applesmc.c), `pwm1_enable` reads 1 for manual and 2 for automatic control. A service hook cannot run during a hard lockup or power loss.

Check `systemctl status mbpfan` and `sensors` immediately after opting in. Stop the workload and revert if fan speed, sensor visibility or temperatures look wrong. Never disable the machine's thermal protections to make a test pass. Do not deliberately stress an unattended vintage laptop.

## Physical tests still required

On a spare matching Air, verify AC and battery transitions in Auto, persistence of a fixed mode, three suspend/resume cycles, fan response, stop-hook handoff and clean removal. Record actual caps after each transition, including a cold boot. Keep the first release labeled experimental until those results are available.
