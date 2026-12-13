# Setup and testing

## Dependencies on CachyOS

Use `bash install.sh` for the interactive install. For an existing, up-to-date Arch-based system, the equivalent manual package list is below. Keep an existing Waydroid installation if it comes from another package.

```sh
sudo pacman -S --needed waydroid cage wlr-randr xorg-xdpyinfo xorg-xwayland \
    python python-pyqt6 qt6-svg qt6-wayland python-evdev
bash install.sh --no-deps
```

The launcher needs Python 3.10 or newer. The CLI runs without Qt. The GUI uses PyQt6, Qt SVG and the platform plugin matching your session. Gamepad support through evdev is optional. Running as root or changing input-device permissions is unnecessary.

Waydroid needs a compatible kernel with Android Binder support. Complete Android initialization in Desktop Mode. The standard Arch package includes D-Bus activation for `waydroid-container.service`. If the distribution disables activation, start that service separately. The launcher never changes its startup policy.

## Automated checks

Run from the repository root as a normal user. The tests use temporary home directories, fake package commands and a simulated Android session. The Qt tests run offscreen. They skip if PyQt6 is unavailable.

```sh
python3 -m unittest discover -s tests -v
shellcheck install.sh waydroid-cage.sh waydroid-gamemode tools/*.sh tests/*.sh
desktop-file-validate Install.desktop
ruff check launcher tests
ruff format --check launcher tests
```

For an additional integration test, install Cage, Xwayland, Xvfb, `xvfb-run`, `xauth`, `wlr-randr` and `xdpyinfo`. Run `bash tests/cage-smoke.sh`. It starts its own X server and headless Wayland compositor, verifies the actual output sizes inside Cage and exercises both legacy launch modes. Only the Waydroid command is simulated. No Android images are required.

To build the single-file installer run `bash tools/build-installer.sh`. The output is `waydroid-gamemode-installer.sh` and the command prints its SHA-256 digest. The bundle contains launcher code, artwork, the installer and the license. It uses local files and needs no Git checkout at install time. Missing packages and Android images still need an internet connection.

## Handheld test checklist

1. In Desktop Mode, use the same account as Steam. Extract the project into a path containing spaces and open `Install.desktop`. Check that it runs the included installer. Existing images should skip the Android download prompt. Confirm a standard Waydroid session can launch Android, then save work and stop it.
2. From **System check**, confirm the display and container status. Launch **Android home**. Check landscape rotation, touch alignment, audio, Wi-Fi and keyboard input. Return to the menu and select an installed app.
3. In Game Mode, leave compatibility tools disabled. Test the D-pad, A and B. Try the panel's native resolution and 1280 × 720. Repeat after sleep and resume, then with a dock or external monitor if available.
4. Exit through Steam during boot and after boot. Verify the shortcut stops, `waydroid status` reports a stopped session and the next launch succeeds. Confirm unrelated Cage processes and system display settings are unchanged.
5. Start a separate Waydroid session. The launcher should explain the conflict and leave it running. Test uninstall and confirm the Android data remains intact.

When reporting a problem, include the model, kernel, display mode, package versions and the step that failed. Inspect the system report and log for personal information before posting.

[English guide](../README.md) · [한국어 가이드](../README.ko.md)
