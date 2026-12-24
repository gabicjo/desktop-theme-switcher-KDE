#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APPLET="$ROOT/desktop-theme-switcher"
EDITOR="$ROOT/theme-editor/run.sh"
BIN_DIR="$HOME/.local/bin"
BIN="$BIN_DIR/desktop-theme-switcher-editor"
APPS_DIR="$HOME/.local/share/applications"
DESKTOP_SRC="$ROOT/theme-editor/desktop-theme-switcher-editor.desktop"
DESKTOP_DST="$APPS_DIR/desktop-theme-switcher-editor.desktop"

if ! command -v kpackagetool6 >/dev/null 2>&1; then
    echo "kpackagetool6 not found. Install the Plasma 6 packages (plasma-workspace / plasma-sdk) and try again." >&2
    exit 1
fi

if [ ! -x "$EDITOR" ]; then
    chmod +x "$EDITOR" 2>/dev/null || true
fi

# 1. Install or upgrade the Plasma widget.
if kpackagetool6 --type Plasma/Applet --upgrade "$APPLET" >/dev/null 2>&1; then
    echo "Widget upgraded."
else
    kpackagetool6 --type Plasma/Applet --install "$APPLET"
    echo "Widget installed."
fi

# 2. Put the editor launcher on PATH.
mkdir -p "$BIN_DIR"
ln -sf "$EDITOR" "$BIN"
echo "Editor launcher: $BIN"

# 3. Install a desktop entry with an absolute Exec path (works even when
#    ~/.local/bin is not in the graphical session PATH).
mkdir -p "$APPS_DIR"
EXEC_ESCAPED="$(printf '%s' "$BIN" | sed 's/[\\"]/\\&/g; s/[`$&|]/\\&/g')"
sed "s|^Exec=.*|Exec=\"$EXEC_ESCAPED\"|" "$DESKTOP_SRC" > "$DESKTOP_DST"
echo "Desktop entry: $DESKTOP_DST"
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
fi

echo
echo "Done. Add 'Desktop Theme Switcher' from the panel's Add Widgets dialog."
echo "The profiles config is created automatically on first use."
