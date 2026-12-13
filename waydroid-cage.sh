#!/usr/bin/env bash
# Keep existing Steam shortcuts: no arguments opens Android, one opens an app.
set -eu
launcher=$(dirname -- "$(readlink -f -- "$0")")/waydroid-gamemode
if [[ ! -f $launcher ]]; then
    launcher="$HOME/.local/bin/waydroid-gamemode"
fi
if [[ ! -f $launcher && -f "$launcher-ko" ]]; then
    launcher="$launcher-ko"
fi
if [[ ! -f $launcher ]]; then
    echo "Install Waydroid Game Mode first (bash install.sh)." >&2
    echo "https://github.com/SwallowKOR/cachyos-waydroid-gamemode" >&2
    exit 1
fi
if [[ $# -eq 0 ]]; then
    set -- --launch
fi
exec bash "$launcher" "$@"
