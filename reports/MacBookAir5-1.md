# MacBookAir5,1 · 11-inch Mid-2012

**Community hardware report, 12 December 2026.** One configured laptop running Omarchy stable. The current machine was inspected in place. The setup tool in this repository has never been applied to it.

[Raw allowlisted readings](reference.json) · [60-second sample](session-sample.json) · [Five-minute sample](five-minute-sample.json) · [Settings inventory](../docs/changes.md)

## What was tested

| Part | Observed configuration |
| --- | --- |
| Model | Apple MacBookAir5,1, firmware 264.0.0.0.0, UEFI |
| Processor | Ivy Bridge Core i7-3667U, two cores, four threads, 2.0 GHz base, 800–3200 MHz available, 4 MiB L3 |
| Instruction sets | SSE4.2, AES, AVX, VT-x. AVX2 absent |
| RAM | 8 GB onboard DDR3L-1600, 7,834 MiB visible to Linux |
| Internal display | Apple Color LCD, 11.6 inches, eDP-1, 1366 × 768 at 60 Hz, scale 1 |
| Graphics | Intel HD 4000 `8086:0166`, i915, Mesa 26.3.1, 350–1150 MHz |
| Video acceleration | libva-intel-driver 2.4.5, VA-API i965. H.264 decode and encode advertised |
| Storage | Apple SSD SM128E. Linux sees 113 GiB on a 6 Gb/s SATA link |
| Boot and filesystem | Limine, 2 GiB FAT32 boot partition, LUKS2 root, Btrfs zstd level 1, separate home, cache and log subvolumes, Snapper root snapshots |
| Wireless | BCM43224 `14e4:4353` rev 01, `wl` 6.30.223.271. NetworkManager connected on 2.4 GHz during inspection |
| Bluetooth | Apple USB `05ac:821f`, btusb and BlueZ |
| Audio | Intel HDA with Cirrus Logic CS4206, PipeWire 1.6.12, WirePlumber 0.5.19 |
| Input | Apple internal Japanese keyboard and trackpad `05ac:024b`, hid_apple, bcm5974, keyd |
| Camera | Built-in FaceTime HD USB `05ac:8510`, uvcvideo |
| Other I/O | USB 3.0 xHCI and Intel DSL3510 Thunderbolt controllers detected |
| Cooling | One Apple SMC fan, 2,000–6,500 RPM reported range |
| Battery | Replacement battery, 5 reported cycles. UPower reported 38 Wh full and 36.48 Wh design |
| Environment | Omarchy 4.6.1-1 stable, Linux 7.3.6-17-omarchy, Hyprland 0.57.2, Wayland, UWSM and Quickshell |

The i7 and 8 GB RAM are the highest options in [Apple's specifications](https://support.apple.com/en-in/112008). The entry configuration shipped with an i5 and 4 GB. The SSD is smaller than the largest offered. The battery controller exposed 5,000 mAh full against a 4,800 mAh design and a raw charge reading of 103%. That inconsistency makes a battery-health estimate misleading. No unplugged runtime claim is made.

## Omarchy rollcall

All ten checks returned `pass` in a live Omarchy session.

| Check | Evidence | Still worth testing |
| --- | --- | --- |
| Wi-Fi | NetworkManager connected through wl | Fresh install, captive portal, reconnect after sleep, both bands |
| Bluetooth | Controller powered through btusb | Pairing, audio stability and reconnect |
| Audio out | One analog PipeWire output | Speaker and headphone listening |
| Audio in | One analog PipeWire input | Recorded microphone quality |
| Panel | eDP panel connected via i915 | External monitor hotplug |
| Backlight | acpi_video0, maximum raw level 15 | Candidate fixes with stock keybindings |
| Touchpad | bcm5974 recognized | Personal gesture preferences |
| Graphics | Mesa Intel HD Graphics 4000 (IVB GT2) | Game compatibility, frame pacing |
| Battery | Charge and health fields readable | Calibration and timed discharge |
| Services | No failed system services | Longer-term reliability |

**Outside rollcall.** The camera was enumerated without recording video. Keyboard illumination and Thunderbolt peripherals need physical checks. Linux selected deep sleep and logind reported suspend on lid close for battery, AC and docked operation. No lid, suspend or power-source transition was forced during this inspection.

## Measurements and limits

- The audited boot totaled **26.847 s** in `systemd-analyze time`. Firmware took 5.051 s, loader 1.747 s, kernel 16.176 s and userspace 3.871 s. Graphical target was reached 3.477 s into userspace. User-manager startup was 236 ms. These values do not measure time to an interactive desktop.
- Early inspection showed approximately 5 GiB available and zero swap used. During a separate working minute with a scheduled backup running at the beginning, median available memory was 3,532 MiB, swap used 12 MiB, CPU busy time 20.53%, CPU package 62–69°C and median fan speed 4,053 RPM. The package throttle counter stayed at zero.
- During 12 separate 25-second windows the wireless interface was up at each start and finish, with no recorded carrier changes or increases in reported receive/transmit errors within each window. The CPU package ranged from 55 to 68°C with zero recorded throttles. This passive observation excludes gaps and does not establish end-to-end packet loss or public network behavior.
- SMART reported PASSED, with zero reallocated sectors, pending sectors or interface CRC errors. The latest recorded extended self-test completed without error. Btrfs device error counters were zero and approximately 86.4 GiB remained free. No additional drive test was run.
- The kernel logged a Broadcom wl warning, and wpa_supplicant reported a signal-monitoring warning. One Bluetooth audio connection attempt was refused. These messages qualify the successful availability checks above.

For repeatable collection and the owner's earlier thermal observations, see the [performance protocol](../docs/performance.md).
