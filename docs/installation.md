# From a bare Mac to a checked desktop

If Omarchy is already installed, start at step 3. This is an independent community preview for the Intel 11-inch Mid-2012 Air. The installer expects Omarchy 4.6-style Hyprland Lua and Quickshell, a standard single-user layout under your home directory and a normal Bash terminal. It never partitions a disk.

## 1. Prepare for a fresh install

- Make a separate backup and check you can read it. Unplug backup drives before choosing an installation target. The official full-disk option erases the selected drive.
- Use the official [Omarchy x86 image and getting-started guide](https://omarchy.org/manual/getting-started/). Write the image to a spare USB stick. Writing it replaces the stick's contents.
- Have AC power and a second way online available. USB phone tethering or a compatible USB Ethernet adapter can help if the Broadcom card needs a different driver. Have the repository ZIP on a separate drive if necessary. It contains the scripts, not the driver packages.
- Hold [Option (⌥) at startup](https://support.apple.com/en-ie/102603) and choose the USB entry, commonly called EFI Boot. If the installer offers the Space-key live session, try the keyboard, Wi-Fi, sound and display there first.
- Check `cat /sys/class/dmi/id/product_name`. This guide is for **MacBookAir5,1**. The 13-inch Air is a different model. On other hardware, use diagnostics only.
- Follow the official installation and encryption prompts. Keep your recovery information somewhere you control. Remove the USB stick when prompted and boot the installed system.

## 2. Start with stock Omarchy

Open a terminal with Super + Return. On an Apple keyboard, Command normally acts as Super. Test internet access, sound, scrolling, sleep and brightness while avoiding the bottom brightness step until you know how to recover.

Run `omarchy rollcall`. Write down what worked before making changes. If the desktop already feels right, keeping the stock installation and contributing a baseline report is valuable.

If you need updates, use `omarchy update` and reboot before installing kernel-dependent packages. Do not mix a newly upgraded kernel package with an older running kernel.

## 3. Get the kit

On GitHub select **Code → Download ZIP** and extract it. Open a terminal in the folder containing `setup.sh`. A clone works too. With a downloaded ZIP, run the following once if execute permissions were lost.

```bash
chmod +x setup.sh diagnostics/*.sh
```

Read the code from the version you downloaded. Use a normal user terminal. Starting the entire installer with sudo is refused. Packages use Omarchy's package commands. Experimental system services request sudo separately.

```bash
./setup.sh --check
./setup.sh --dry-run
./setup.sh --report
```

The preview shows applicable changes and conflicts. The report writes only to your terminal unless you redirect it. See [how to share readings](performance.md).

## 4. Choose only what you need

```bash
./setup.sh --recommended
```

`--recommended` walks through the four safe everyday components (`wallpaper`, `brightness`, `graphics`, `widget`) without touching Wi-Fi or experimental power/cooling services. Preview it first with `./setup.sh --dry-run --recommended`. To review all nine options instead, run `./setup.sh`, or pass specific names with `./setup.sh --install wallpaper brightness widget`. Every component still asks before applying changes; pressing Enter declines it.

| Option | When it helps | What to expect |
| --- | --- | --- |
| `wallpaper` | The wallpaper renderer keeps the fan busy | Choose a still JPEG, PNG or WebP first. Keeps that image, disables intros and adds a pause request for Owe at user-service startup if installed. Log out and in |
| `brightness` | Minimum brightness leaves a black screen or adjustments get stuck | Rebinds internal display brightness keys and Alt/Shift variants. The lit minimum is raw 1. Ctrl keyboard-light controls are unchanged |
| `dark` | You specifically want the panel to go fully dark | Requires the previous component. Up raises 0 to 1. Read [recovery](recovery.md) first |
| `graphics` | `vainfo` cannot initialize Ivy Bridge video decoding | Adds `libva-intel-driver` and `libva-utils` when missing. Sets `LIBVA_DRIVER_NAME=i965` in the UWSM session. Log out and in |
| `widget` | You want quick thermal feedback | Adds a temperature button to the right side of the Omarchy bar with more readings on hover |
| `effects` | You prefer less visual work | Uses the packaged no-animations toggle. The reference machine keeps blur and window animations |
| `wifi` | The exact BCM43224 adapter fails or stalls on the stock driver | See the wireless section below. Never select solely because you own the same laptop |
| `power` and `cooling` | Experienced testers with a matching i7 | Read [power and cooling](power.md) first. These are separate experimental system changes |

Changes are applied component by component. If a later component fails, earlier successful components stay recorded. Re-running setup skips recorded components. To replace an installed release, undo its changes with that checkout first.

## 5. Wireless recovery path

If Wi-Fi works reliably, retain the working driver. The reference Air needed extra setup. Its working end state does not settle which driver is best for every router.

1. Confirm the exact chip with `lspci -nnk -d 14e4:4353`. A different PCI ID is outside this recipe.
2. Establish backup connectivity and keep it available through the first reboot. Avoid changing drivers remotely over Wi-Fi.
3. Run `./setup.sh --dry-run wifi` and then `./setup.sh --install wifi`. This selects the proprietary Broadcom driver. The preview requires the Omarchy kernel, matching headers or matching headers in the package database, and no conflicting b43 firmware selection.
4. Check `dkms status` and `modinfo -k "$(uname -r)" -F filename wl`. Look for an installed module for the running kernel. If either check fails, see [recovery](recovery.md) before rebooting. The script never forces a live module swap.
5. Reboot when ready. Check `lspci -nnk -d 14e4:4353` for `Kernel driver in use: wl` and run `omarchy rollcall wifi`. Test reconnect after sleep and after the next kernel upgrade.

The package supplies its own blacklist rules. This kit adds none. The reference driver logged a kernel warning. There are mixed throughput reports in [the upstream discussion](https://github.com/omacom/omarchy/pull/10910). No public Wi-Fi portal bypass or connectivity automation is included.

## 6. Verify

Run `./setup.sh --verify` in a normal desktop session. It requires all ten reference checks to pass. A powered-off radio can cause a skip. The command does not switch devices on. Check `hyprctl configerrors` and `vainfo --display drm --device /dev/dri/renderD128` if relevant. Test audio playback, typing, brightness, resume and webcam capture locally. Physical tests matter even when all automated checks pass.

Keep your checkout for `./setup.sh --uninstall`. If anything is unexpected, stop and use [the recovery guide](recovery.md).
