# Make the 11-inch 2012 MacBook Air easier to set up on the official image

Could we use the existing hardware checks to help owners of `MacBookAir5,1` through two first-boot problems?

1. **Broadcom BCM43224, PCI `14e4:4353`.** The installed 4.6.1 Broadcom rule recognizes `14e4:43a0` and `14e4:4331`. My 5,1 connects with the packaged `wl` module. [PR #10910](https://github.com/omacom/omarchy/pull/10910) already covers this chip. I'd like to help validate fresh-install support, including whether the matching headers and driver are available without Wi-Fi. A driver change for machines already working well deserves separate testing.
2. **Brightness recovery.** The built-in ACPI backlight exposes raw 0–15. [The existing 5,1 retest](https://github.com/omacom/omarchy/issues/12762#issuecomment-7591136019) shows that percentage adjustments can get stuck at zero. Could both the shell shortcut and CLI raise brightness from raw 0 to at least 1? A lit minimum works well for newcomers. I personally like being able to dim all the way to black with a reliable way back up.

On this configured 5,1, Omarchy 4.6.1 passed all ten hardware checks. The UI feels smooth with normal window animations and blur, with a still background and live wallpaper paused. The existing low-memory zram settings are already useful. I would keep fan curves, custom power budgets and visual preferences opt-in in the [community kit](https://github.com/a-polle/omarchy-macbook-air-2012).

For validation I'd compare the stock image with a candidate on the same hardware, record the Wi-Fi module before and after reboot, test reconnect after suspend, and try both brightness paths at the bottom and top of the range. I can share the sanitized baseline. A fresh-install comparison is still needed.
