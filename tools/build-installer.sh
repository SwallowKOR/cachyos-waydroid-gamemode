#!/usr/bin/env bash
# Build a single offline launcher installer. System packages still use pacman.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
output=${1:-waydroid-gamemode-installer.sh}
{
    cat <<'HEADER'
#!/usr/bin/env bash
# Waydroid Game Mode · https://github.com/SwallowKOR/cachyos-waydroid-gamemode
# Extract the bundled launcher to an isolated directory. Run as a normal user.
set -euo pipefail
temp_dir=$(mktemp -d)
trap 'rm -rf -- "$temp_dir"' EXIT
base64 --decode <<'PAYLOAD' | tar -xzf - --no-same-owner -C "$temp_dir"
HEADER
    tar --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner \
        --mode='u+rwX,go+rX,go-w' -czf - LICENSE install.sh waydroid-gamemode waydroid-cage.sh \
        launcher/*.py launcher/art/*.svg | base64
    cat <<'FOOTER'
PAYLOAD
bash "$temp_dir/install.sh" "$@"
FOOTER
} > "$output"
chmod 755 "$output"
sha256sum "$output"
