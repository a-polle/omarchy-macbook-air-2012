# What changed on the reference Air?

This is a point-in-time comparison of effective settings, local overrides and Omarchy 4.6.1's shipped files. There is no untouched pre-install image to diff against. A local file's presence alone does not establish that its setting helped. The kit deliberately leaves personal settings and unproven tweaks alone.

## Desktop and responsiveness

| Area | Reference Air | Community kit |
| --- | --- | --- |
| Wallpaper | Tokyo Night, static WebP. Background intros disabled. The Owe user service has a post-start pause override. No `owe-render` process was present at inspection | `wallpaper` keeps an existing still background, turns off intros and requests pause at subsequent Owe starts |
| Visual effects | Animation and blur on, shadows off, glassy bar, dock blur rule, dwindle layout, native resolution and 1× scale | Leaves these alone. `effects` separately loads Omarchy's no-animations flag |
| Desktop chrome | Custom status, battery, storage, clock, notification, agenda and unread mail widgets. Dock at bottom, background automatic | `widget` adds one temperature item with a tooltip. Preserves the rest of the layout |
| Browser | Chrome on Wayland, dark-mode overrides, standard accelerated video flags. i965 selected in the UWSM session | `graphics` handles i965 only. Browser video decode needs application-level verification |
| Screensaver | Extra snow scene, 150-second screensaver, independent local idle and lock policy | Leaves idle, lock and screensaver policies untouched |
| Input | Natural scrolling, Japanese layout, Fcitx5 with Mozc, keyd remaps for Japanese keys, Command and Option unswapped | No language or keyboard layout edits |
| Special keys | F3 for screenshot, Launchpad for screensaver, Eject for lock. Raw ±1 display backlight keys with dark level allowed | `brightness` starts at a lit floor of 1. `dark` allows 0. Includes Shift bounds and Alt step bindings |
| Application choices | Foot, Plain, Chrome, Thunderbird, browser-based mail, customized shortcuts and app list. A personal update hook keeps an unwanted launcher hidden | No app removals, browser profile import or shortcut replacement outside the chosen light controls |

The live wallpaper pause and the background intro toggle solve different problems. Disabling the intro alone does not stop a looping video. The reference also has a theme-change hook for the wallpaper engine. Check the renderer again after a theme change.

## Hardware and power

- **Broadcom.** The reference has `broadcom-wl-dkms` and matching kernel headers. The package supplies blacklist rules. Two additional local files repeat those rules. The kit does not copy the duplicates. Wi-Fi power saving is off in the local TLP policy and the shipped NetworkManager setting also selects off.
- **Power controller.** A custom service applies limits at boot, resume and mains changes. It is currently pinned to Performance, including on battery. Its Auto mode would use Performance on AC and Saver unplugged. The kit uses Balanced on AC in Auto. See [profile differences](power.md).
- **TLP.** The machine has TLP enabled and power-profiles-daemon masked. The local policy uses schedutil at a minimum 800 MHz, runtime power management, PCIe powersupersave, SATA med_power_with_dipm, USB autosuspend, sound power saving, Wi-Fi power saving off and Wake-on-LAN off. The controller owns maximum CPU, turbo, GPU and package limits. The kit avoids importing the TLP policy and skips power installation with a competing manager.
- **Cooling.** Modules for RAPL, package temperature and power clamping are preloaded. thermald runs with an 88 °C `x86_pkg_temp` backstop (`intel_powerclamp` then ACPI `Processor`) because stock trip points are unset on this model. mbpfan waits for Apple SMC sensors, with an exit hook to return the fan to firmware control. The reference uses 55/68/80°C parameters and polls every two seconds. The kit offers independent experimental controls with additional checks, the same 88 °C `thermald` backstop (when none is already present), and bounded retries.
- **Lid and sleep.** Effective policy is suspend in all three lid states, including external power. A later local rule supersedes an older external-power exception. Deep sleep selected. The kit keeps each owner's lid policy.
- **Storage housekeeping.** Local filename indexing is restricted to AC. The SSD uses asynchronous discard. Root snapshots, trim and backup timers exist. The kit does not change storage, scheduling or backup destinations.

## Memory and system tuning

Omarchy's [low-memory installer](https://github.com/omacom/omarchy/blob/quattro/install/hardware/low-memory.sh) already gives this 8 GB system roughly one RAM-sized zstd zram device and swappiness 100. There is no second zram service to install. Desktop memory management also includes earlyoom and systemd-oomd.

Additional local values were audited, with no isolated performance comparison. The preview leaves these untouched.

| Setting | Observed |
| --- | --- |
| `vm.vfs_cache_pressure` | 50 |
| `fs.inotify.max_user_instances` | 8192 |
| `net.ipv4.tcp_rmem` | 4096 87380 16777216 |
| `net.ipv4.tcp_fastopen` | 3 confirmed on the host. TCP congestion control was bbr |
| `vm.dirty_writeback_centisecs` | Local controller sets 500 / 1000 / 3000 for Performance / Balanced / Saver. Readback 500 |
| System memory policy | Shipped Omarchy low-memory configuration, 7,834 MiB zram measured |

## Personal services excluded from distribution

The reference setup also has mail workspaces and notifications, calendar integration, a private VPN shortcut, remote desktop and display helpers, sync, encrypted backups, dictation, terminal and coding tools. Those are described for context only. No personal plugins, login data, network profiles, account settings, calendar links, backup configuration, machine IDs or private service files ship here.
