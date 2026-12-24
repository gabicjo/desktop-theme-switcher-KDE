#!/usr/bin/env bash
# Build desktop-theme-switcher-editor RPM (bundles theme-editor/.venv).
# This script only BUILDS the .rpm; it does not install anything.
# To install afterwards (manual, optional):
#   sudo dnf install ~/rpmbuild-dts/RPMS/x86_64/desktop-theme-switcher-editor-0.1.0-1.fc45.x86_64.rpm
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="$ROOT/theme-editor"
SPEC="$ROOT/packaging/desktop-theme-switcher-editor.spec"
# IMPORTANT: build in a path WITHOUT spaces/parentheses. This repo lives
# under ".../Projetos (novos)/..." and rpmbuild's generated %prep script
# does an unquoted cd into the builddir, which breaks on '(' / spaces:
#   "/var/tmp/rpm-tmp.XXX: linha 3: erro de sintaxe ... token inesperado `('"
# So the topdir defaults to ~/rpmbuild-dts (override with DTS_RPM_TOPDIR).
TOP="${DTS_RPM_TOPDIR:-$HOME/rpmbuild-dts}"

if ! command -v rpmbuild >/dev/null 2>&1; then
  echo "rpmbuild not found. Install build tools first:" >&2
  echo "  sudo dnf install -y rpm-build" >&2
  exit 1
fi

# Sanity checks on the payload that will be bundled.
for f in "$SRC/main.py" "$SRC/run.sh" "$SRC/desktop-theme-switcher-editor.desktop" "$SRC/.venv/bin/python"; do
  if [ ! -e "$f" ]; then
    echo "Missing required payload: $f" >&2
    exit 1
  fi
done

mkdir -p "$TOP/SPECS" "$TOP/SOURCES" "$TOP/BUILD" "$TOP/RPMS"
cp "$SPEC" "$TOP/SPECS/"

# Stage sources (excluding VCS/caches) where the spec expects them via
# %{_sourcedir}/theme-editor-src == $TOP/SOURCES/theme-editor-src.
STAGE="$TOP/SOURCES/theme-editor-src"
rm -rf "$STAGE"
mkdir -p "$STAGE"
cp "$SRC/main.py" "$SRC/run.sh" "$SRC/desktop-theme-switcher-editor.desktop" "$STAGE/"
cp -a "$SRC/.venv" "$STAGE/.venv"
find "$STAGE/.venv" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true

rpmbuild -bb "$TOP/SPECS/desktop-theme-switcher-editor.spec" \
  --define "_topdir $TOP" \
  --define "dts_srcdir $STAGE"

echo "Built:"
find "$TOP/RPMS" -name 'desktop-theme-switcher-editor-*.rpm' -print
echo "Not installed. To install manually: sudo dnf install <rpm above>"
