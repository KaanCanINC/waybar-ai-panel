#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
root=$(pwd -P)
bar="$HOME/.config/waybar"
backup="$HOME/.local/state/waybar-ai-panel/$(date +%Y%m%d-%H%M%S)-$$"
umask 077
mkdir -p "$HOME/.local/bin" "$bar/modules"
link_file() {
    local src="$root/$1" dest="$2"
    if [[ "$dest" -ef "$src" ]]; then return; fi
    if [[ -e "$dest" || -L "$dest" ]]; then
        [[ ! -d "$dest" ]] || exit 1
        mkdir -p "$backup"
        cp -a "$dest" "$backup/"
        echo "Yedek $backup/${dest##*/}"
    fi
    ln -s "$src" "$dest.new.$$"
    mv -Tf "$dest.new.$$" "$dest"
}
link_file panel.py "$HOME/.local/bin/ai-panel"
link_file ai-panel.jsonc "$bar/modules/ai-panel.jsonc"
link_file ai-panel.css "$bar/ai-panel.css"
echo 'Waybar modülü hazır. Yerleşim ve CSS için README.md dosyasına bakın.'
