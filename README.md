# Omarchy on the 11-inch MacBook Air (2012)

**MacBookAir5,1 · Community preview 0.1.1 · Tested desktop running Omarchy 4.6.1**

How well can a 14-year-old Intel Air run a modern Wayland desktop? On mine, surprisingly well. I kept the window animations, blur and glassy bar. I picked a still wallpaper, disabled background intros and paused the live wallpaper engine. Browsing and light coding feel extremely smooth.

**A fair warning about this particular Air** — it has the 2.0 GHz Core i7, 8 GB RAM and a new replacement battery. Those were [Apple's top CPU and memory options](https://support.apple.com/en-in/112008). I'd love reports from the i5 and 4 GB models.

[Start here](docs/installation.md) · [Hardware report](reports/MacBookAir5-1.md) · [Everyday settings](docs/changes.md) · [Measurements](docs/performance.md) · [Undo changes](docs/recovery.md)

## Try stock Omarchy first

Use the [official x86 installer](https://omarchy.org/manual/getting-started/). Back up your files first. A full-disk installation erases the selected drive. Keep a USB tether or Ethernet adapter handy in case Wi-Fi needs work.

The Air felt close to ready straight away. I did have to sort out Broadcom Wi-Fi. I later adjusted the brightness keys, cooling, power settings and wallpaper. Your machine may need fewer changes.

**Already on Omarchy?** Download the [preview ZIP](https://github.com/a-polle/omarchy-macbook-air-2012/releases/download/v0.1.1-preview/omarchy-macbook-air-2012-v0.1.1-preview.zip) or use **Code → Download ZIP**, extract it and open a terminal in the folder containing `setup.sh`. Review the scripts before installing. Use your regular account.

```bash
# If a ZIP extractor dropped the execute bits
chmod +x setup.sh diagnostics/*.sh

# These checks make no configuration changes
./setup.sh --check
./setup.sh --dry-run
./setup.sh --verify
```

If everything works, you're done. To apply the safe everyday set (`wallpaper`, `brightness`, `graphics`, `widget`) in one go, preview or run `--recommended`. Every component still asks before applying changes. Or run `./setup.sh` to review all nine options individually:

```bash
./setup.sh --dry-run --recommended
./setup.sh --recommended
```

This is an independent post-install kit. The [physical report](reports/MacBookAir5-1.md) comes from an already configured machine. The new installer and rollback have been tested on simulated machines. **A fresh installation on a spare Air is still needed.** The power and cooling options are experimental.

For a custom JSON status bar, see the optional [Rust status reader](tools/mba12-status) on the main branch.

## What you can choose

| Component | What changes |
| --- | --- |
| `wallpaper` | Keeps your still image, disables intro playback and requests a pause when the Owe wallpaper service starts. Window animations and blur stay on if you have them enabled |
| `brightness` | Steps through the internal panel's 16 hardware levels. Stops at a lit minimum of 1 and can raise from zero |
| `dark` | Lets you dim the screen all the way to black if you explicitly want that behavior |
| `graphics` | Selects the Intel i965 VA-API video driver for Ivy Bridge |
| `widget` | Adds a compact, read-only temperature display with fan speed, RAM use and power mode on hover |
| `wifi` | Offers the packaged wl driver for the exact BCM43224 adapter. Keep a reliable existing driver |
| `effects` | Optional reduction of window effects on slower setups |
| `power` and `cooling` | Separate [i7-only experiments](docs/power.md) for power ceilings and fan management. Read the tradeoffs first |

![Isolated Omarchy bar preview of the optional 58-degree temperature widget](docs/assets/widget.png)

The installer checks the model and relevant devices. It leaves other models in diagnostic mode. No custom ISO, desktop replacement, personal dotfiles or automatic upload. It uses a Bash entry point and Python's standard library. The official package tools handle optional installs.

Run `./setup.sh --uninstall` from the same checkout to reverse recorded settings. Package removal is separate. [Read the recovery guide](docs/recovery.md) before switching wireless drivers or experimenting with power controls.

## What actually works?

On this configured machine **all 10 Omarchy hardware checks passed**, including Wi-Fi, Bluetooth, analog input and output, panel, backlight, touchpad, graphics, battery reporting and services. Detection alone can't test a microphone recording, a whole travel day or ten sleep cycles.

| Reference machine | Result |
| --- | --- |
| Intel HD 4000 | Mesa hardware rendering at 1366 × 768, 60 Hz. H.264 decode available through i965 |
| Memory | 8 GB RAM, 7.65 GiB compressed zram supplied by Omarchy |
| Wi-Fi | Broadcom BCM43224, `14e4:4353` with `wl` |
| One working minute | 66°C median CPU package, 20.53% CPU busy, zero package throttle events since boot. A backup was running at the start |
| Storage | Apple SATA SSD, SMART passed, zero Btrfs device errors |
| Battery | New pack, five reported cycles. No runtime estimate |

[Full readings](reports/reference.json) · [What changed compared with stock](docs/changes.md) · [Reproduce the tests](docs/performance.md)

## Why I wanted to share this

I've found Omarchy far easier to use on this Air than the other operating systems I tried. Public Wi-Fi stands out. On one previous system I spent hours trying to get connected without success. On this configured Air I've had zero trouble joining public Wi-Fi. My 15-inch 2015 MacBook Pro running Omarchy has given me considerably more trouble with heat and lag. These are personal observations across different machines and networks.

I wouldn't recommend this Air for heavy video editing or running local AI models. I haven't tested gaming. If you have, please share the game, resolution, settings and how it held up after a while.

## Help the next owner

Run `./setup.sh --report` and review the output before sharing. Reports from fresh installs, base models and older batteries are especially welcome. See [Contributing](CONTRIBUTING.md) and the existing Omarchy work on [Broadcom Wi-Fi](https://github.com/omacom/omarchy/pull/10910) and [brightness recovery](https://github.com/omacom/omarchy/issues/12762).

Thanks to the Omarchy community for making this possible. **This started with a cute little laptop whose design I fell in love with. It's become my reliable daily driver for travel, mainly for browsing, light coding and everyday work.**
