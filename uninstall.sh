#!/usr/bin/env bash
set -euo pipefail

APPLET_ID="com.github.tae.desktopthemeswitcher"
BIN="$HOME/.local/bin/desktop-theme-switcher-editor"
DESKTOP="$HOME/.local/share/applications/desktop-theme-switcher-editor.desktop"

if command -v kpackagetool6 >/dev/null 2>&1; then
    removed=0
    for name in "$APPLET_ID" "desktop-theme-switcher"; do
        if kpackagetool6 --type Plasma/Applet --remove "$name" >/dev/null 2>&1; then
            removed=1
            break
        fi
    done
    if [ "$removed" -eq 1 ]; then
        echo "Widget removed."
    else
        echo "Widget was not installed, skipping."
    fi
else
    echo "kpackagetool6 not found, skipping widget removal." >&2
fi

rm -f "$BIN"
rm -f "$DESKTOP"
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1 || true
fi

echo "Removed editor launcher and desktop entry."
echo "Your profiles config was kept: ~/.config/desktop-theme-switcher/profiles.json"
