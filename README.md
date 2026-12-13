# Waydroid Game Mode

**English** · [한국어판 설치 안내](README.ko.md) · [Testing on a handheld](docs/testing.md) · [MIT license](LICENSE)

Launch Android or a specific Android app from Steam Game Mode on **CachyOS Handheld**. Pick a target, resolution and display mode with the D-pad, touch or keyboard. The launcher remembers your choices.

![Waydroid Game Mode showing the Android home shortcut at 1280 × 800](docs/launcher-en.png)

## Install in Desktop Mode

[Download the ZIP](https://github.com/SwallowKOR/cachyos-waydroid-gamemode/archive/refs/heads/main.zip), extract it and open **Install Waydroid Game Mode** (`Install.desktop`). The default launcher and installer are in English on every system.

For the [Korean edition](README.ko.md), open `Install-ko.desktop` or run `bash install.sh --lang ko`. Each installer adds its own shortcut. You can use both side by side with the same settings, apps and Android data.

If the icon does not open, run `bash install.sh` in the extracted folder. If you already have the standalone installer, run `bash waydroid-gamemode-installer.sh` in its download folder. Use one method as your regular user.

1. Pacman offers to install missing packages. On first setup choose **y** for the default Android image (Vanilla), **g** for Google apps (GAPPS), or **Enter** to skip the download. GAPPS may require [device certification](https://docs.waydro.id/faq/google-play-certification). Existing Waydroid images are left alone.
2. Choose **y** to request a Steam shortcut when the [CachyOS Handheld helper](https://github.com/CachyOS/CachyOS-Handheld/blob/main/usr/bin/steamos-add-to-steam) is available. Skip it if you already have a shortcut.
3. Check Steam for **Waydroid Game Mode**. If missing, use **Games → Add a Non-Steam Game** and select it or browse to `~/.local/bin/waydroid-gamemode`. Keep forced Proton compatibility **off**.
4. Return to Game Mode, open the shortcut, and launch **Android home** first. Waydroid exports app shortcuts after Android unlocks. Reopen the launcher to see installed apps.

The installer uses `sudo` only for missing system packages and first-time Android initialization. Subsequent launches run as your desktop user. You need a Waydroid-compatible kernel, working graphics and a graphical login with D-Bus. [Waydroid setup guide](https://docs.waydro.id/usage/install-on-desktops)

## Controls

| Action | Gamepad | Keyboard |
| --- | --- | --- |
| Move or browse a list | D-pad | Arrows |
| Select | A / South | Enter |
| Go back or close the launcher | B / East | Esc |

Touch a setting to change it. If the pad is unavailable to Linux applications, map those keys in Steam Input. The launcher handles its own menu. Android games determine their own controller support. Use Steam's **Exit game** to end a running session in Game Mode.

## Display modes

| Mode | When to use it |
| --- | --- |
| Auto | Prefers Cage over X11/XWayland in Gamescope and over Wayland on a Wayland desktop. Tries the other available backend if Cage cannot open its display. |
| Cage · X11 / XWayland | Try this first if the Game Mode screen stays black. |
| Cage · Wayland | Nest on the host Wayland socket. |
| Wayland Direct | Use a working Wayland desktop without Cage. The host controls the resolution. |

The launcher only resizes **Cage's private output**. If the compositor rejects a mode, it keeps its default size. The launcher leaves the host's monitor settings and `kernel.pid_max` alone. It refuses to take over an active Waydroid session.

## Steam launch options and CLI

Leave launch options empty for the menu, use `--launch` for Android home, or enter a package ID for a dedicated game shortcut. The same arguments work in a terminal.

```bash
~/.local/bin/waydroid-gamemode --check
~/.local/bin/waydroid-gamemode --list-apps
~/.local/bin/waydroid-gamemode --launch --backend x11 --resolution 1280x800
~/.local/bin/waydroid-gamemode com.android.settings
~/.local/bin/waydroid-gamemode --lang ko
```

The English command is `waydroid-gamemode`. The Korean shortcut uses `waydroid-gamemode-ko`. Override either language for one launch with `--lang en` or `--lang ko`. This only changes the launcher language. Android keeps its own language settings.

Direct launches use the saved display settings unless overridden. The old `waydroid-cage.sh [package]` entry point still launches directly. If your Steam shortcut points to a standalone 2025 script, change its target to the installed launcher. Files copied out of the old project are never overwritten.

## Troubleshooting

- **Instant exit in Game Mode** — Point Steam at the new launcher, turn off Proton and run **System check**. The new launch path removes the runtime `sudo` calls discussed in [issue #1](https://github.com/SwallowKOR/cachyos-waydroid-gamemode/issues/1).
- **Another session is active** — Save your Android work. Close the old session with `waydroid session stop` before switching displays.
- **Not initialized** — In Desktop Mode run `sudo waydroid init` once. If D-Bus cannot activate the installed service, try `sudo systemctl start waydroid-container.service`.
- **Boot timeout** — The launcher waits up to 90 seconds. Check `waydroid status` and `waydroid log` in Desktop Mode. Confirm that Android works on the desktop first. ARM-only games, DRM and anti-cheat can have separate compatibility requirements.
- **Missing apps** — Start Android once and install the app. The picker reads visible `waydroid.*.desktop` entries. A package ID can also be launched directly.

The last run is logged at `~/.local/state/waydroid-gamemode/launcher.log`. Check the report for paths and package names before sharing it. Preferences are in `~/.config/waydroid-gamemode/settings.json`. XDG data, state and config overrides are respected.

## Update or remove

Run the installer from a newer copy to update. Reuse the existing Steam shortcut. For a manual dependency setup, run `bash install.sh --no-deps` after installing the packages in [the test and setup notes](docs/testing.md).

```bash
bash "${XDG_DATA_HOME:-$HOME/.local/share}/waydroid-gamemode/install.sh" --uninstall
```

This removes the shared launcher and both installed language shortcuts. Remove any Steam shortcuts separately. Uninstalling keeps Waydroid, its Android data, system packages, settings and logs.
