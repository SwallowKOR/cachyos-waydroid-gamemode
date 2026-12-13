#!/usr/bin/env bash
# Opt-in integration test. Exercises real wlroots, Wayland and X11, with no
# Android, system service or interaction with an existing display.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export PATH="$tmp/bin:$PATH" HOME="$tmp"
export XDG_RUNTIME_DIR="$tmp/run" XDG_STATE_HOME="$tmp/state" XDG_CONFIG_HOME="$tmp/config"
export WLR_RENDERER=pixman CALLS="$tmp/commands" REAL_CAGE=1
unset STEAM_RUNTIME SteamAppId SteamGameId XAUTHORITY WAYLAND_DISPLAY WAYLAND_SOCKET DISPLAY GAMESCOPE_WAYLAND_DISPLAY
mkdir -m 700 "$tmp/bin" "$tmp/run"
install -m 755 tests/fake_command.py "$tmp/bin/waydroid"
log="$XDG_STATE_HOME/waydroid-gamemode/launcher.log"
verify() {
    cat "$log"
    grep -Fq "$1 px (current)" "$log"
    grep -Fq "$2" "$log"
    grep -qx 'running' "$log"
    grep -qx 'Finished' "$log"
}
# A Desktop Mode name can linger in the environment after its socket is gone.
# Cage should be able to allocate that name for its own new output.
WAYLAND_DISPLAY=wayland-0 timeout 25 xvfb-run -a -s '-screen 0 1280x800x24' ./waydroid-cage.sh
verify 1280x800 "waydroid show-full-ui"
WLR_BACKENDS=headless timeout 25 cage -- ./waydroid-cage.sh org.example.game --resolution 1920x1080 --backend wayland
verify 1920x1080 "waydroid app launch org.example.game"
