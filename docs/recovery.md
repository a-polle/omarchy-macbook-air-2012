# Recovery and removal

## Normal rollback

Use the same checkout and the same desktop account that installed the kit.

```bash
./setup.sh --uninstall
```

Review the prompt. The tool restores files it changed and removes drop-ins it added. It reverts managed service changes and attempts to return power controls to their first recorded values for this boot. Log out and back in, or reboot after driver and power changes.

- Other packages stay installed. A separate question offers to remove `broadcom-wl-dkms` only if this kit added it. The Omarchy removal command may also remove unused dependencies. Decline if you need it or lack backup connectivity.
- Previously installed packages are never selected for removal. Review the list of new packages before deciding if any leftover utilities or headers should remain. Do not remove the headers needed for your current DKMS modules.
- A live desktop layout edit made after installation is preserved when the kit removes its own widget. Other edited managed files stop rollback. Review these changes first.
- The per-user undo journal is `~/.local/state/omarchy-air2012/state.json`. The experimental services have a root-owned journal under `/var/lib/omarchy-air2012/`. They can contain copies of prior configuration. Keep both private, and keep the checkout available until rollback succeeds.

If a managed file has been edited, save your version separately, compare with the corresponding file in your original kit version, and restore the kit version before retrying. A missing file created by the kit can be left absent. Never replace the whole shell configuration with a stock template just to remove one widget.

## Screen too dark

On the 16-level internal panel, try Shift + brightness up, then a normal up press. From an already available local terminal or TTY as the logged-in user, the direct recovery command is

```bash
brightnessctl -d acpi_video0 set 8
```

This requests a raw midrange value. The optional bindings affect internal panel keys. The shell's own slider and direct percentage commands remain upstream behavior. External monitors use their own controls. If a keybinding reload reports errors, check `hyprctl configerrors` before doing more.

## Wireless driver failed

Use tethering or wired networking. Check `uname -r`, `dkms status` and `modinfo -k "$(uname -r)" -F filename wl`. If the build failed, keep a working session open. A newly installed package can already include blacklists that take effect on the next boot. Use the uninstaller to undo the package choice or complete a coherent Omarchy update with matching headers. Do not force an in-use wireless module out of the kernel.

Inspect `/etc/modprobe.d` for local rules from older experiments. The project never adds a Broadcom blacklist. Removing the package cannot undo independently created files. If the package was already installed, the script leaves it alone.

## Power or fan issue

Stop heavy activity. If the optional fan service is causing problems, use `sudo systemctl stop mbpfan.service` and check `systemctl status mbpfan.service` along with `sensors`. A failure to restore automatic fan control warrants a shutdown and investigation before further use. Avoid repeating an unsuccessful thermal test.

Run the uninstaller to turn off the kit's services and restore the earlier manager. If a live limit cannot be restored, reboot after disabling the kit's power unit and diagnose before re-enabling it. The last profile is persistent while installed. Inspect `journalctl -b -u air2012-power.service -u mbpfan.service` locally. Do not post raw logs.

## Wallpaper or desktop

Removing the pause override affects future Owe starts. If you explicitly want live playback again after removal, use `owe resume` if Owe is installed. A previously disabled intro remains disabled. For the ordinary visual effects, check the Omarchy appearance settings. The user environment for VA-API changes on the next login.

Snapper root snapshots may help recover system files. Home is a separate subvolume on the reference machine. Keep a separate backup of personal data.
