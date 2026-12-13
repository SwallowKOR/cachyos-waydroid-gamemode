#!/usr/bin/env bash
# User-local installation. Only pacman and optional first-time initialization use sudo.
set -euo pipefail

name=waydroid-gamemode
src=$(dirname -- "$(readlink -f -- "$0")")
data=${XDG_DATA_HOME:-"$HOME/.local/share"}
dest="$data/$name"
link="$HOME/.local/bin/$name"
desktop="$data/applications/$name.desktop"
marker="X-Waydroid-Game-Mode-Installer=true"
files=(waydroid-gamemode waydroid-cage.sh install.sh LICENSE
       launcher/{common,controller,display,gui,host,main,session,widgets}.py
       launcher/art/{horizon,icon}.svg)

say() {
    if [[ ${LANGUAGE:-${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}} == ko* ]]; then
        printf '%s\n' "$2"
    else
        printf '%s\n' "$1"
    fi
}

fail() {
    say "$1" "$2" >&2
    exit 1
}

case ${1:-} in
    -h|--help)
        echo "Usage: bash install.sh [--no-deps | --uninstall]"
        echo "  --no-deps    Copy launcher files only. No sudo or system changes."
        echo "  --uninstall  Remove this launcher only. Keep Android, settings and logs."
        exit 0 ;;
    ""|--no-deps|--uninstall) ;;
    *) fail "Unknown option. See --help." "알 수 없는 옵션입니다. --help를 확인하세요." ;;
esac
(( $# <= 1 )) || fail "Choose one option." "하나의 옵션만 선택하세요."
(( EUID != 0 )) || fail "Run this installer without sudo." "sudo 없이 일반 사용자로 설치하세요."
[[ $data == /* && $HOME == /* && $data$HOME != *$'\n'* ]] ||
    fail "Invalid home or data path." "홈 또는 데이터 경로가 잘못되었습니다."

# An unrelated launcher or desktop entry must never be silently replaced.
if [[ -L $dest || -L "$dest/launcher" || -L "$dest/launcher/art" || -L "$dest/.installed" ]] ||
   [[ -e $dest && ! -f "$dest/.installed" && ${1:-} != --uninstall ]]; then
    fail "Unmanaged directory: $dest" "사용 중인 다른 디렉터리입니다. $dest"
fi
if [[ ${1:-} == --uninstall ]]; then
    if [[ -L $link && $(readlink -- "$link") == "$dest/$name" ]]; then
        rm -- "$link"
    fi
    if [[ -f $desktop ]] && grep -Fqx "$marker" "$desktop"; then
        rm -- "$desktop"
    fi
    if [[ -f "$dest/.installed" ]]; then
        for file in "${files[@]}" .installed; do
            rm -f -- "$dest/$file"
        done
        rmdir -- "$dest/launcher/art" "$dest/launcher" "$dest" 2>/dev/null || true
    fi
    say "Launcher removed. Waydroid and your Android data were kept." "런처를 제거했습니다. Waydroid와 Android 데이터는 유지됩니다."
    exit 0
fi

if [[ ( -e $link || -L $link ) && $(readlink -- "$link" || true) != "$dest/$name" ]]; then
    fail "File already exists: $link" "이미 사용 중인 파일입니다. $link"
fi
if [[ -L $desktop ]] || { [[ -e $desktop ]] && ! grep -Fqx "$marker" "$desktop"; }; then
    fail "File already exists: $desktop" "이미 사용 중인 파일입니다. $desktop"
fi
for file in "${files[@]}"; do
    [[ -f $src/$file ]] || fail "Missing $file. Extract the whole project first." "$file 파일이 없습니다. 프로젝트 전체를 압축 해제하세요."
done

if [[ ${1:-} != --no-deps ]]; then
    command -v pacman >/dev/null || fail "pacman required. For manual setup use --no-deps." "pacman이 필요합니다. 수동 설치 시 --no-deps를 사용하세요."
    packages=(python python-pyqt6 qt6-svg qt6-wayland python-evdev
              cage wlr-randr xorg-xdpyinfo)
    if ! command -v Xwayland >/dev/null; then
        packages+=(xorg-xwayland)
    fi
    if ! command -v waydroid >/dev/null; then
        packages+=(waydroid)
    fi
    missing=()
    for package in "${packages[@]}"; do
        pacman -T "$package" >/dev/null 2>&1 || missing+=("$package")
    done
    if (( ${#missing[@]} )); then
        say "Install missing packages using pacman" "누락된 패키지를 pacman으로 설치합니다."
        sudo pacman -S --needed "${missing[@]}"
    fi
    if [[ ! -f /var/lib/waydroid/waydroid.cfg ]]; then
        answer=
        if [[ -t 0 ]]; then
            say "Download Android now? [y] Vanilla  [g] Google apps (GAPPS)  [Enter] Skip" \
                "Android 이미지를 받을까요? [y] 기본(Vanilla)  [g] Google 앱 포함(GAPPS)  [Enter] 건너뛰기"
            read -r answer || answer=
        fi
        case $answer in
            [yY]) sudo waydroid init ;;
            [gG]) sudo waydroid init -s GAPPS ;;
            *) say "Before the first launch, run sudo waydroid init in Desktop Mode." "첫 실행 전에 데스크톱 모드에서 sudo waydroid init을 실행하세요." ;;
        esac
    fi
fi

install -d -- "$dest/launcher/art" "$(dirname -- "$link")" "$(dirname -- "$desktop")"
touch -- "$dest/.installed"
for file in "${files[@]}"; do
    mode=644
    case $file in *.sh|waydroid-gamemode) mode=755 ;; esac
    if [[ ! "$src/$file" -ef "$dest/$file" ]]; then
        install -m "$mode" -- "$src/$file" "$dest/$file"
    fi
done
ln -sfnT -- "$dest/$name" "$link"

# Escape desktop-entry string values, then Exec quoting and field codes.
exec_path=$(printf '%s' "$link" | sed -e 's/\\/\\\\\\\\/g' -e 's/[$"`]/\\\\&/g' -e 's/%/%%/g')
icon_path=$(printf '%s' "$dest/launcher/art/icon.svg" | sed 's/\\/\\\\/g')
# KDE checks the executable before expanding %% in arguments. Keep the
# direct Steam target for normal paths and shift a literal % to an argument.
exec_prefix=
if [[ $link == *%* ]]; then
    exec_prefix="/usr/bin/env "
fi
cat > "$desktop" <<ENTRY
[Desktop Entry]
Type=Application
Name=Waydroid Game Mode
Comment=Launch Android or an app in Steam Game Mode
Comment[ko]=Steam 게임 모드에서 Android 또는 앱 실행
Exec=$exec_prefix"$exec_path"
Icon=$icon_path
Terminal=false
Categories=Game;
StartupNotify=false
$marker
ENTRY
chmod 644 "$desktop"

say "Installed Waydroid Game Mode." "Waydroid Game Mode를 설치했습니다."
say "In Steam, add Waydroid Game Mode as a non-Steam game. Leave Proton off." "Steam에서 Waydroid Game Mode를 비 Steam 게임으로 추가하세요. Proton은 끄세요."
printf '%s\n' "$link"

# CachyOS Handheld ships this helper. It asks Steam to import the .desktop
# file without modifying shortcuts.vdf. Its path argument must be literal.
if [[ ${1:-} != --no-deps && -t 0 ]] && command -v steamos-add-to-steam >/dev/null; then
    resolved=$(realpath -- "$desktop")
    if [[ $resolved != *'"'* && $resolved != *"\\"* && $resolved != *$'\n'* ]]; then
        say "Add this launcher to Steam now? Skip if already added. [y/N]" "지금 Steam에 등록할까요? 이미 추가했다면 건너뛰세요. [y/N]"
        if read -r answer && [[ $answer == [yY] ]]; then
            if steamos-add-to-steam "$resolved"; then
                say "Sent to Steam. Check your library." "Steam에 등록을 요청했습니다. 라이브러리를 확인하세요."
            else
                say "Automatic import failed. Add the launcher manually in Steam." "자동 등록에 실패했습니다. Steam에서 직접 추가하세요."
            fi
        fi
    fi
fi
