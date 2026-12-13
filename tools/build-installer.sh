#!/usr/bin/env bash
# Build a single offline launcher installer. System packages still use pacman.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
language=en
if [[ ${1:-} == --lang && $# -ge 2 ]]; then
    language=$2
    shift 2
fi
if [[ $language != en && $language != ko || ${1:-} == --* || $# -gt 1 ]]; then
    echo "Usage: bash tools/build-installer.sh [--lang en|ko] [output]" >&2
    exit 1
fi
suffix=
if [[ $language == ko ]]; then suffix=-ko; fi
output=${1:-waydroid-gamemode-installer$suffix.sh}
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
        --mode='u+rwX,go+rX,go-w' -czf - LICENSE install.sh waydroid-gamemode waydroid-gamemode-ko waydroid-cage.sh \
        launcher/*.py launcher/art/*.svg | base64
    cat <<FOOTER
PAYLOAD
bash "\$temp_dir/install.sh" --lang "$language" "\$@"
FOOTER
} > "$output"
chmod 755 "$output"
sha256sum "$output"
