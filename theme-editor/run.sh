#!/usr/bin/env bash
set -euo pipefail

# Resolve symlinks: when invoked via ~/.local/bin/desktop-theme-switcher-editor
# -> .../theme-editor/run.sh, BASH_SOURCE is the symlink path. Without this,
# DIR becomes ~/.local/bin and main.py is not found there.
SOURCE="${BASH_SOURCE[0]}"
RESOLVED="$SOURCE"
if command -v readlink >/dev/null 2>&1; then
  RESOLVED="$(readlink -f "$SOURCE" 2>/dev/null || echo "$SOURCE")"
fi
DIR="$(cd "$(dirname "$RESOLVED")" && pwd -P)"

# Prefer the project venv (where PySide6 is installed via uv/pip).
# Fall back to `uv run` if available, then system python3.
if [ -x "$DIR/.venv/bin/python" ]; then
  exec "$DIR/.venv/bin/python" "$DIR/main.py" "$@"
elif command -v uv >/dev/null 2>&1 && [ -f "$DIR/pyproject.toml" ]; then
  exec uv --project "$DIR" run python "$DIR/main.py" "$@"
else
  exec python3 "$DIR/main.py" "$@"
fi
