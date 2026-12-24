#!/usr/bin/env python3
import json
import os
import re
import socket
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon, QPixmap, QColor, QPalette, QFont
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QListWidget, QListWidgetItem,
    QHBoxLayout, QVBoxLayout, QFormLayout, QLineEdit, QPushButton,
    QFileDialog, QLabel, QMessageBox, QComboBox, QSplitter, QGroupBox,
    QScrollArea, QFrame, QSizePolicy, QGridLayout, QToolButton, QStyleFactory,
    QColorDialog
)

APP_TITLE = "Desktop Theme Switcher Editor"
DEFAULT_CONFIG = Path.home() / ".config/desktop-theme-switcher/profiles.json"

PROFILE_KEYS = ["name", "wallpaper", "colorScheme", "iconTheme", "applicationStyle", "plasmaStyle", "windowDecoration", "vscodeColorTheme", "vscodeIconTheme", "konsoleColorScheme", "spicetifyColorScheme", "obsidianVault", "obsidianAccentColor"]
SPICETIFY_THEMES = [
    "blue-dark", "blue-light", "gray-dark", "gray-light",
    "green-dark", "green-light", "orange-dark", "orange-light",
    "purple-dark", "purple-light", "red-dark", "red-light",
    "rose-pine", "rose-pine-moon", "rose-pine-dawn", "tokyo-night",
]
KONSOLE_DIR = Path.home() / ".local/share/konsole"
PROMPT = f"{os.environ.get('USER') or os.environ.get('LOGNAME') or 'user'}@{socket.gethostname() or 'localhost'}"


def konsole_default_profile():
    """Return the Konsole default profile Path from ~/.config/konsolerc, or None."""
    rc = Path.home() / ".config" / "konsolerc"
    name = ""
    try:
        section = None
        for raw in rc.read_text(errors="ignore").splitlines():
            line = raw.strip()
            if line.startswith("[") and line.endswith("]"):
                section = line[1:-1]
                continue
            if section == "Desktop Entry" and re.match(r"DefaultProfile\s*=", line):
                name = line.split("=", 1)[1].strip()
                break
    except Exception:
        return None
    if not name:
        return None
    p = Path(os.path.expanduser(name))
    return p if p.is_absolute() else KONSOLE_DIR / name


def konsole_note() -> str:
    prof = konsole_default_profile()
    target = str(prof) if prof else "the Konsole default profile (DefaultProfile in ~/.config/konsolerc)"
    return ("Only schemes installed in ~/.local/share/konsole (*.colorscheme) are listed. "
            f"Sets ColorScheme in {target} when the profile is applied.")

_HEX_RE = re.compile(r"^#?([0-9a-fA-F]{6})$")


def normalize_hex(s) -> str:
    """Return '#RRGGBB' (uppercase) for a valid 6-digit hex, else ''."""
    t = str(s or "").strip()
    if not t:
        return ""
    m = _HEX_RE.match(t)
    if not m:
        return ""
    return "#" + m.group(1).upper()


def expand_home(p: str) -> str:
    if not p:
        return p
    return os.path.expanduser(p)


def default_profiles():
    """Starter profiles that only use themes shipped with Plasma 6."""
    return [
        {
            "name": "Breeze Dark",
            "colorScheme": "BreezeDark",
            "iconTheme": "breeze-dark",
            "applicationStyle": "Breeze",
            "plasmaStyle": "breeze-dark",
            "windowDecoration": "org.kde.breeze",
        },
        {
            "name": "Breeze Light",
            "colorScheme": "BreezeLight",
            "iconTheme": "breeze",
            "applicationStyle": "Breeze",
            "plasmaStyle": "breeze",
            "windowDecoration": "org.kde.breeze",
        },
    ]


def find_sample_image() -> str:
    candidates = [
        "/usr/share/wallpapers/Next/contents/images/1920x1080.png",
        "/usr/share/wallpapers/Next/contents/images_dark/1920x1080.png",
        "/usr/share/wallpapers/Breeze/contents/images/1920x1080.png",
    ]
    # also look for any wallpaper image
    for base in ["/usr/share/wallpapers", str(Path.home() / ".local/share/wallpapers")]:
        b = Path(base)
        if b.exists():
            for pat in ["*/contents/images/*1920*.png", "*/contents/images/*1920*.jpg",
                        "*/contents/images/*.png", "*/contents/images/*.jpg"]:
                for p in sorted(b.glob(pat)):
                    candidates.append(str(p))
    for c in candidates:
        if os.path.isfile(c):
            return c
    return ""


def run_cmd(args):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=5)
        if r.returncode == 0:
            return r.stdout.strip()
    except Exception:
        pass
    return ""


def clean_list_entry(line: str) -> str:
    """Clean one line from plasma-apply-* --list-* output.

    Output is localized and annotates the active item, e.g.:
      "* GruvboxColors (esquema de cores atual)"
      "* breeze-dark (current theme for this Plasma session)"
      "* BreezeDark"
    Header lines end with ':' ("Você tem os seguintes ...:").
    Returns the bare scheme/theme name, or '' for header/blank lines.
    Stripping the trailing "(...)" regardless of language is essential:
    saving the annotation literally makes plasma-apply-* fail to find
    the theme at apply time.
    """
    t = str(line or "").strip()
    if not t or t.endswith(":"):
        return ""
    t = t.lstrip("* ").strip()
    t = re.sub(r"\s*\([^)]*\)\s*$", "", t).strip()
    return t


def list_color_schemes():
    schemes = []
    out = run_cmd(["plasma-apply-colorscheme", "--list-schemes"])
    if out:
        for line in out.splitlines():
            entry = clean_list_entry(line)
            if entry:
                schemes.append(entry)
    # fallback scan
    if not schemes:
        for base in [Path.home() / ".local/share/color-schemes", Path("/usr/share/color-schemes")]:
            if base.exists():
                for p in base.glob("*.colors"):
                    schemes.append(p.stem)
    # dedupe preserve order
    seen = set()
    res = []
    for s in schemes:
        if s not in seen:
            seen.add(s)
            res.append(s)
    return sorted(res, key=str.lower)


def list_plasma_styles():
    styles = []
    out = run_cmd(["plasma-apply-desktoptheme", "--list-themes"])
    if out:
        for line in out.splitlines():
            entry = clean_list_entry(line)
            if entry:
                styles.append(entry)
    if not styles:
        for base in [Path.home() / ".local/share/plasma/desktoptheme", Path("/usr/share/plasma/desktoptheme")]:
            if base.exists():
                for p in base.iterdir():
                    if p.is_dir():
                        styles.append(p.name)
    seen = set()
    res = []
    for s in styles:
        if s and s not in seen:
            seen.add(s)
            res.append(s)
    return sorted(res, key=str.lower)


def list_icon_themes():
    themes = []
    for base in [Path.home() / ".local/share/icons", Path("/usr/share/icons")]:
        if not base.exists():
            continue
        for p in base.iterdir():
            if p.is_dir() and (p / "index.theme").exists():
                themes.append(p.name)
    # filter common non-themes
    hidden = {"hicolor", "locolor"}
    res = sorted({t for t in themes if t not in hidden}, key=str.lower)
    # put hicolor at end if present
    for h in ["hicolor"]:
        if h in themes:
            res.append(h)
    return res


def list_window_decorations():
    # Common breeze naming + scan aurorae
    decos = ["org.kde.breeze", "org.kde.kwin.aurorae"]
    for base in [Path.home() / ".local/share/aurorae/themes", Path("/usr/share/aurorae/themes")]:
        if base.exists():
            for p in base.iterdir():
                if p.is_dir():
                    decos.append(p.name)
    # kwin decorations metadata (best-effort)
    for base in [Path("/usr/share/kwin/decorations"), Path.home() / ".local/share/kwin/decorations"]:
        if base.exists():
            for p in base.iterdir():
                if p.is_dir():
                    decos.append(p.name)
    seen = set()
    res = []
    for d in decos:
        if d and d not in seen:
            seen.add(d)
            res.append(d)
    return res


def vscode_config_dirs():
    """User settings directories for common VS Code-family installs."""
    home = Path.home()
    xdg = Path(os.environ.get("XDG_CONFIG_HOME") or (home / ".config"))
    return [
        xdg / "Code" / "User",
        xdg / "Code - OSS" / "User",
        xdg / "Code - Insiders" / "User",
        xdg / "VSCodium" / "User",
        home / ".var/app/com.visualstudio.code/config/Code/User",
        home / ".var/app/com.visualstudio.code-oss/config/Code - OSS/User",
        home / ".var/app/com.visualstudio.code-insiders/config/Code - Insiders/User",
        home / ".var/app/com.vscodium.codium/config/VSCodium/User",
    ]


def vscode_settings_path() -> Path:
    """Path of the first existing settings.json, else the default VS Code path."""
    candidates = [d / "settings.json" for d in vscode_config_dirs()]
    for p in candidates:
        if p.is_file():
            return p
    return candidates[0]


def vscode_note() -> str:
    return ("Sets workbench.colorTheme and workbench.iconTheme in "
            f"{vscode_settings_path()} when the profile is applied.")


def vscode_extension_dirs():
    home = Path.home()
    return [
        home / ".vscode" / "extensions",
        home / ".vscode-oss" / "extensions",
        home / ".vscode-insiders" / "extensions",
        home / ".var/app/com.visualstudio.code/data/vscode/extensions",
        home / ".var/app/com.visualstudio.code-oss/data/vscode/extensions",
        home / ".var/app/com.visualstudio.code-insiders/data/vscode/extensions",
        home / ".var/app/com.vscodium.codium/data/vscode/extensions",
    ]


def _list_vscode_contributed(field, id_first):
    """List theme names from installed VS Code-family extensions.

    id_first=True returns theme ids (for workbench.iconTheme); otherwise
    labels (for workbench.colorTheme, which stores labels).
    """
    names = []
    for ext_dir in vscode_extension_dirs():
        if not ext_dir.is_dir():
            continue
        for pkg in sorted(ext_dir.glob("*/package.json")):
            try:
                data = json.loads(pkg.read_text(encoding="utf-8-sig", errors="ignore"))
            except Exception:
                continue
            themes = (data.get("contributes") or {}).get(field) or []
            for t in themes:
                if isinstance(t, dict):
                    order = ("id", "label") if id_first else ("label", "id")
                    name = str(t.get(order[0]) or t.get(order[1]) or "").strip()
                    if name:
                        names.append(name)
    seen = set()
    res = []
    for n in names:
        if n not in seen:
            seen.add(n)
            res.append(n)
    return sorted(res, key=str.lower)


def list_vscode_themes():
    return _list_vscode_contributed("themes", False)


def list_vscode_icon_themes():
    return _list_vscode_contributed("iconThemes", True)


def list_konsole_schemes():
    """Names (file stems) of Konsole color schemes in ~/.local/share/konsole."""
    if not KONSOLE_DIR.is_dir():
        return []
    return sorted((p.stem for p in KONSOLE_DIR.glob("*.colorscheme")), key=str.lower)


def parse_konsole_scheme(name: str):
    """Return {section: QColor} from ~/.local/share/konsole/<name>.colorscheme."""
    path = KONSOLE_DIR / f"{name}.colorscheme"
    res = {}
    if not name or not path.is_file():
        return res
    section = None
    try:
        for raw in path.read_text(errors="ignore").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("[") and line.endswith("]"):
                section = line[1:-1]
                continue
            if section and "=" in line:
                k, v = line.split("=", 1)
                if k.strip() == "Color":
                    parts = [x.strip() for x in v.split(",")]
                    if len(parts) >= 3:
                        try:
                            res[section] = QColor(int(parts[0]), int(parts[1]), int(parts[2]))
                        except Exception:
                            pass
    except Exception:
        pass
    return res


def list_application_styles():
    # Common Plasma 6 / KDE styles
    styles = ["Breeze", "Fusion", "Windows", "Oxygen"]
    # try to discover from QStyleFactory
    try:
        styles = list(QStyleFactory.keys()) or styles
    except Exception:
        pass
    # ensure Breeze present
    if "Breeze" not in styles:
        styles.insert(0, "Breeze")
    seen = set()
    res = []
    for s in styles:
        if s not in seen:
            seen.add(s)
            res.append(s)
    return res


def parse_colors_file(name: str):
    # Returns dict of role->QColor for preview
    # search for name.colors
    candidates = []
    for base in [Path.home() / ".local/share/color-schemes", Path("/usr/share/color-schemes")]:
        p = base / f"{name}.colors"
        if p.exists():
            candidates.append(p)
    if not candidates:
        # try case-insensitive match
        for base in [Path.home() / ".local/share/color-schemes", Path("/usr/share/color-schemes")]:
            if base.exists():
                for p in base.glob("*.colors"):
                    if p.stem.lower() == name.lower():
                        candidates.append(p)
    res = {}
    if not candidates:
        return res
    path = candidates[0]
    section = None
    try:
        for raw in path.read_text(errors="ignore").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("[") and line.endswith("]"):
                section = line[1:-1]
                continue
            if "=" in line and section in ("Colors:View", "Colors:Window", "Colors:Button", "Colors:Selection"):
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip()
                if k in ("BackgroundNormal", "ForegroundNormal", "DecorationFocus"):
                    parts = [p.strip() for p in v.split(",")]
                    if len(parts) >= 3:
                        try:
                            r, g, b = int(parts[0]), int(parts[1]), int(parts[2])
                            res[f"{section}.{k}"] = QColor(r, g, b)
                        except Exception:
                            pass
    except Exception:
        pass
    return res


def find_icon_in_theme(theme: str, icon_name: str, size=48) -> str:
    # manual lookup
    bases = [Path.home() / ".local/share/icons" / theme, Path("/usr/share/icons") / theme]
    # read inherits
    inherits = ["hicolor", "breeze", "Adwaita"]
    for base in bases:
        idx = base / "index.theme"
        if idx.exists():
            try:
                for line in idx.read_text(errors="ignore").splitlines():
                    if line.lower().startswith("inherits="):
                        inherits = [x.strip() for x in line.split("=", 1)[1].split(",") if x.strip()] + inherits
            except Exception:
                pass
    search_themes = [theme] + inherits
    exts = [".svg", ".png"]
    for t in search_themes:
        for base in [Path.home() / ".local/share/icons" / t, Path("/usr/share/icons") / t]:
            if not base.exists():
                continue
            # common locations
            patterns = [
                f"{size}x{size}/*/{icon_name}",
                f"{size}/*/{icon_name}",
                f"scalable/*/{icon_name}",
                f"*/{size}*/{icon_name}",
                f"*/{icon_name}",
            ]
            for pat in patterns:
                for ext in exts:
                    for p in base.glob(pat + ext):
                        return str(p)
    # fallback breeze/hicolor generic
    for base in [Path("/usr/share/icons/breeze"), Path("/usr/share/icons/hicolor")]:
        if base.exists():
            for ext in exts:
                for p in base.rglob(icon_name + ext):
                    return str(p)
    return ""


class IconPreviewWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._theme = ""
        self._layout = QGridLayout(self)
        self._layout.setContentsMargins(8, 8, 8, 8)
        self._layout.setSpacing(8)
        self._labels = []
        self._names = [
            ("folder", "Folder"),
            ("user-home", "Home"),
            ("preferences-system", "Settings"),
            ("image-x-generic", "Image"),
            ("internet-web-browser", "Web"),
            ("system-file-manager", "Files"),
        ]
        for i, (icon, name) in enumerate(self._names):
            cell = QVBoxLayout()
            icon_lbl = QLabel()
            icon_lbl.setFixedSize(48, 48)
            icon_lbl.setAlignment(Qt.AlignCenter)
            icon_lbl.setFrameShape(QFrame.NoFrame)
            text_lbl = QLabel(name)
            text_lbl.setAlignment(Qt.AlignCenter)
            text_lbl.setStyleSheet("color: palette(mid); font-size: 10px;")
            w = QWidget()
            vl = QVBoxLayout(w)
            vl.setContentsMargins(4, 4, 4, 4)
            vl.setSpacing(4)
            vl.addWidget(icon_lbl, 0, Qt.AlignCenter)
            vl.addWidget(text_lbl, 0, Qt.AlignCenter)
            self._layout.addWidget(w, 0, i)
            self._labels.append((icon, icon_lbl))
        self._layout.setColumnStretch(len(self._names), 1)

    def set_theme(self, theme: str):
        self._theme = theme
        for icon_name, lbl in self._labels:
            path = find_icon_in_theme(theme, icon_name, 48) if theme else ""
            if not path:
                # try generic fallback without theme preference
                path = find_icon_in_theme("breeze", icon_name, 48)
            pix = QPixmap(path) if path else QPixmap()
            if not pix.isNull():
                lbl.setPixmap(pix.scaled(48, 48, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                lbl.setText("")
            else:
                lbl.setPixmap(QPixmap())
                lbl.setText("?")
                lbl.setAlignment(Qt.AlignCenter)


class ColorPreviewWidget(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(90)
        self.setFrameShape(QFrame.StyledPanel)
        self._colors = {}

    def set_scheme(self, name: str):
        self._colors = parse_colors_file(name) if name else {}
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        from PySide6.QtGui import QPainter, QFontMetrics
        p = QPainter(self)
        r = self.rect().adjusted(8, 8, -8, -8)
        # background
        win = self._colors.get("Colors:Window.BackgroundNormal", self.palette().color(QPalette.Window))
        view = self._colors.get("Colors:View.BackgroundNormal", self.palette().color(QPalette.Base))
        btn = self._colors.get("Colors:Button.BackgroundNormal", self.palette().color(QPalette.Button))
        sel = self._colors.get("Colors:Selection.DecorationFocus", self.palette().color(QPalette.Highlight))
        win_fg = self._colors.get("Colors:Window.ForegroundNormal", self.palette().color(QPalette.WindowText))
        view_fg = self._colors.get("Colors:View.ForegroundNormal", self.palette().color(QPalette.Text))

        p.fillRect(r, win)
        # window area label
        p.setPen(win_fg)
        p.drawText(r.adjusted(8, 4, -8, -4), Qt.AlignLeft | Qt.AlignTop, "Window")
        # view card
        view_rect = r.adjusted(10, 28, -r.width()//2 - 5, -10)
        p.fillRect(view_rect, view)
        p.setPen(view_fg)
        p.drawText(view_rect.adjusted(8, 6, -8, -6), Qt.AlignLeft | Qt.AlignTop, "View / Text")
        # button
        btn_rect = r.adjusted(r.width()//2 + 5, 28, -120, -r.height()//2 + 5)
        p.fillRect(btn_rect, btn)
        p.setPen(self._colors.get("Colors:Button.ForegroundNormal", win_fg))
        p.drawText(btn_rect, Qt.AlignCenter, "Button")
        # selection accent
        sel_rect = r.adjusted(r.width()//2 + 5, r.height()//2 + 10, -120, -10)
        p.fillRect(sel_rect, sel)
        p.setPen(QColor("#ffffff"))
        p.drawText(sel_rect, Qt.AlignCenter, "Selection")
        # swatches
        swatches = [("Window", win), ("View", view), ("Button", btn), ("Accent", sel)]
        x = r.right() - 100
        y = r.top() + 28
        for name, col in swatches:
            p.fillRect(x, y, 18, 18, col)
            p.setPen(win_fg)
            p.drawRect(x, y, 18, 18)
            p.drawText(x + 24, y + 14, name)
            y += 22
        p.end()


class WindowPreviewWidget(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(140)
        self.setFrameShape(QFrame.StyledPanel)
        self._deco = "org.kde.breeze"
        self._sample = find_sample_image()
        self._wallpaper = ""

    def set_decoration(self, deco: str):
        self._deco = deco or "org.kde.breeze"
        self.update()

    def set_wallpaper(self, path: str):
        self._wallpaper = path or ""
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        from PySide6.QtGui import QPainter
        from PySide6.QtCore import QRectF
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect().adjusted(10, 10, -10, -10)

        # desktop background (sample photo like settings apps do)
        img_path = self._wallpaper if (self._wallpaper and os.path.isfile(self._wallpaper)) else self._sample
        if img_path and os.path.isfile(img_path):
            pix = QPixmap(img_path)
            if not pix.isNull():
                scaled = pix.scaled(r.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                x = r.x() + (r.width() - scaled.width()) // 2
                y = r.y() + (r.height() - scaled.height()) // 2
                p.drawPixmap(int(x), int(y), scaled)
            else:
                p.fillRect(r, QColor("#3b5d7a"))
        else:
            p.fillRect(r, QColor("#3b5d7a"))

        # fake window
        win = r.adjusted(r.width()//6, 12, -r.width()//6, -10)
        # shadow
        shadow = win.adjusted(3, 3, 3, 3)
        p.fillRect(shadow, QColor(0, 0, 0, 40))
        # titlebar
        title_h = 28
        title = QRectF(win.left(), win.top(), win.width(), title_h)
        body = QRectF(win.left(), win.top() + title_h, win.width(), win.height() - title_h)
        deco = (self._deco or "").lower()
        if "dark" in deco:
            title_col = QColor("#2b2f36")
            text_col = QColor("#f0f0f0")
        else:
            title_col = QColor("#e6e8eb")
            text_col = QColor("#202020")
        p.fillRect(title, title_col)
        p.fillRect(body, QColor("#fcfcfc"))

        # window buttons (right)
        bx = win.right() - 24
        by = win.top() + 7
        for col in [QColor("#e57373"), QColor("#f2c94c"), QColor("#81c784")]:
            p.setBrush(col)
            p.setPen(Qt.NoPen)
            p.drawEllipse(int(bx), int(by), 12, 12)
            bx -= 18

        # title text
        p.setPen(text_col)
        font = p.font()
        font.setPointSize(9)
        p.setFont(font)
        p.drawText(title.adjusted(10, 0, -70, 0), Qt.AlignVCenter | Qt.AlignLeft, "Window Preview")

        # body text
        p.setPen(QColor("#444"))
        p.drawText(body.adjusted(12, 8, -12, -8), Qt.AlignLeft | Qt.AlignTop, f"Decoration: {self._deco}")
        # border
        p.setPen(QColor(0, 0, 0, 60))
        p.setBrush(Qt.NoBrush)
        p.drawRect(win)
        p.end()


class KonsolePreviewWidget(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(120)
        self.setFrameShape(QFrame.StyledPanel)
        self._scheme = ""

    def set_scheme(self, name: str):
        self._scheme = name
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        from PySide6.QtGui import QPainter
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        colors = parse_konsole_scheme(self._scheme) if self._scheme else {}
        bg = colors.get("Background", self.palette().color(QPalette.Base))
        fg = colors.get("Foreground", self.palette().color(QPalette.Text))
        def c(key, default):
            return colors.get(key, default)
        r = self.rect().adjusted(8, 8, -8, -8)
        p.fillRect(r, bg)

        if not self._scheme:
            p.setPen(fg)
            p.drawText(r, Qt.AlignCenter, "No Konsole scheme selected")
            p.end()
            return

        if not colors:
            p.setPen(fg)
            p.drawText(r, Qt.AlignCenter, f"Scheme not found on disk: {self._scheme}")
            p.end()
            return

        # color strip at the bottom: 16 ANSI colors
        strip_h = 16
        sw = r.width() / 16.0
        for i in range(8):
            p.fillRect(int(r.left() + i * sw), r.bottom() - strip_h, int(sw) + 1, strip_h, c(f"Color{i}", fg))
        for i in range(8):
            p.fillRect(int(r.left() + (i + 8) * sw), r.bottom() - strip_h, int(sw) + 1, strip_h, c(f"Color{i}Intense", c(f"Color{i}", fg)))

        font = QFont("Monospace")
        font.setPointSize(9)
        p.setFont(font)
        fm = p.fontMetrics()
        lh = fm.height() + 4
        x0 = r.left() + 10
        y = r.top() + 8

        # line 1: prompt
        segments = [
            (PROMPT, c("Color2Intense", fg)),
            (":", fg), ("~", c("Color4Intense", fg)),
            ("$ ", fg), ("ls --color", fg),
        ]
        x = x0
        for text, col in segments:
            p.setPen(col)
            p.drawText(x, y + fm.ascent(), text)
            x += fm.horizontalAdvance(text)

        # line 2: colored listing
        y += lh
        x = x0
        for i, word in enumerate(["Desktop", "Documents", "Downloads", "Pictures", "Music", "Videos"]):
            col = c(f"Color{i + 1}Intense", c(f"Color{i + 1}", fg))
            p.setPen(col)
            p.drawText(x, y + fm.ascent(), word)
            x += fm.horizontalAdvance(word + "  ")

        # line 3: output text
        y += lh
        p.setPen(fg)
        p.drawText(x0, y + fm.ascent(), "file.txt   notes.md   script.sh")

        # line 4: selection + cursor
        y += lh
        sel_bg = c("Color4", fg)
        sel_fg = bg
        sel_text = "selected text"
        p.fillRect(x0, y, fm.horizontalAdvance(sel_text) + 6, fm.height(), sel_bg)
        p.setPen(sel_fg)
        p.drawText(x0 + 3, y + fm.ascent(), sel_text)
        cx = x0 + fm.horizontalAdvance(sel_text) + 10
        p.fillRect(cx, y, fm.horizontalAdvance(" "), fm.height(), fg)

        # last line: dim text
        y += lh
        if y + fm.height() < r.bottom() - strip_h:
            p.setPen(c("ForegroundFaint", fg))
            p.drawText(x0, y + fm.ascent(), f"{PROMPT}:~$ _")
        p.end()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.resize(1180, 720)
        cfg = os.environ.get("DTS_CONFIG", str(DEFAULT_CONFIG))
        self.config_path = Path(os.path.expanduser(cfg))
        self.profiles = []
        self.current_index = -1
        self.loading = False
        self.dirty = False
        self._konsole_missing_value = ""
        self._spicetify_missing_value = ""
        self.sample_image = find_sample_image()

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # top bar
        top = QHBoxLayout()
        self.path_label = QLabel()
        self.path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.path_label.setStyleSheet("color: palette(mid);")
        top.addWidget(QLabel("Config:"))
        top.addWidget(self.path_label, 1)
        self.reload_btn = QPushButton("Reload")
        self.save_btn = QPushButton("Save")
        self.save_btn.setDefault(True)
        top.addWidget(self.reload_btn)
        top.addWidget(self.save_btn)
        root.addLayout(top)

        splitter = QSplitter()
        splitter.setChildrenCollapsible(False)
        root.addWidget(splitter, 1)

        # left: profile list
        left = QWidget()
        left_l = QVBoxLayout(left)
        left_l.setContentsMargins(0, 0, 0, 0)
        left_l.setSpacing(6)
        left_l.addWidget(QLabel("Profiles"))
        self.list = QListWidget()
        self.list.setMinimumWidth(240)
        # Smooth wheel scrolling and a scrollbar once the list is long.
        self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.list.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.list.verticalScrollBar().setSingleStep(24)
        left_l.addWidget(self.list, 1)
        btns = QHBoxLayout()
        self.new_btn = QPushButton("New")
        self.duplicate_btn = QPushButton("Duplicate")
        self.duplicate_btn.setToolTip("Create a copy of the selected profile")
        self.remove_btn = QPushButton("Remove")
        btns.addWidget(self.new_btn)
        btns.addWidget(self.duplicate_btn)
        btns.addWidget(self.remove_btn)
        left_l.addLayout(btns)
        splitter.addWidget(left)

        # right: editor
        right = QScrollArea()
        right.setWidgetResizable(True)
        right.setFrameShape(QFrame.NoFrame)
        editor = QWidget()
        self.form_host = QVBoxLayout(editor)
        self.form_host.setContentsMargins(4, 0, 0, 0)
        self.form_host.setSpacing(10)
        right.setWidget(editor)
        splitter.addWidget(right)
        splitter.setSizes([280, 900])

        # General
        general = QGroupBox("General")
        gf = QFormLayout(general)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Profile name (e.g. Night)")
        gf.addRow("Name:", self.name_edit)
        self.form_host.addWidget(general)

        # Wallpaper
        wall = QGroupBox("Wallpaper (desktop + lock screen)")
        wl = QVBoxLayout(wall)
        row = QHBoxLayout()
        self.wallpaper_edit = QLineEdit()
        self.wallpaper_edit.setPlaceholderText("/path/to/wallpaper.jpg")
        self.wallpaper_browse = QPushButton("Browse…")
        row.addWidget(self.wallpaper_edit, 1)
        row.addWidget(self.wallpaper_browse)
        wl.addLayout(row)
        self.wallpaper_preview = QLabel()
        self.wallpaper_preview.setMinimumHeight(180)
        self.wallpaper_preview.setAlignment(Qt.AlignCenter)
        self.wallpaper_preview.setFrameShape(QFrame.StyledPanel)
        self.wallpaper_preview.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.wallpaper_preview.setText("Wallpaper preview")
        wl.addWidget(self.wallpaper_preview)
        hint = QLabel("This image is used as the profile preview and applied to desktop + lock screen.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: palette(mid);")
        wl.addWidget(hint)
        self.form_host.addWidget(wall)

        # Color scheme
        color = QGroupBox("Color scheme")
        cl = QVBoxLayout(color)
        row = QHBoxLayout()
        self.color_combo = QComboBox()
        self.color_combo.setEditable(True)
        self.color_combo.setInsertPolicy(QComboBox.NoInsert)
        row.addWidget(QLabel("Scheme:"))
        row.addWidget(self.color_combo, 1)
        cl.addLayout(row)
        self.color_preview = ColorPreviewWidget()
        cl.addWidget(self.color_preview)
        self.form_host.addWidget(color)

        # Icons
        icons = QGroupBox("Icons")
        il = QVBoxLayout(icons)
        row = QHBoxLayout()
        self.icon_combo = QComboBox()
        self.icon_combo.setEditable(True)
        self.icon_combo.setInsertPolicy(QComboBox.NoInsert)
        row.addWidget(QLabel("Icon theme:"))
        row.addWidget(self.icon_combo, 1)
        il.addLayout(row)
        self.icon_preview = IconPreviewWidget()
        il.addWidget(self.icon_preview)
        self.form_host.addWidget(icons)

        # Application style
        app = QGroupBox("Application style")
        al = QVBoxLayout(app)
        row = QHBoxLayout()
        self.appstyle_combo = QComboBox()
        self.appstyle_combo.setEditable(True)
        self.appstyle_combo.setInsertPolicy(QComboBox.NoInsert)
        row.addWidget(QLabel("Style:"))
        row.addWidget(self.appstyle_combo, 1)
        al.addLayout(row)
        self.appstyle_preview = self._make_widget_preview()
        al.addWidget(self.appstyle_preview)
        self.form_host.addWidget(app)

        # Plasma style
        plasma = QGroupBox("Plasma style")
        pl = QVBoxLayout(plasma)
        row = QHBoxLayout()
        self.plasma_combo = QComboBox()
        self.plasma_combo.setEditable(True)
        self.plasma_combo.setInsertPolicy(QComboBox.NoInsert)
        row.addWidget(QLabel("Plasma style:"))
        row.addWidget(self.plasma_combo, 1)
        pl.addLayout(row)
        self.plasma_note = QLabel("Plasma style is applied to the desktop shell/panel. Select an installed style or type one.")
        self.plasma_note.setWordWrap(True)
        self.plasma_note.setStyleSheet("color: palette(mid);")
        pl.addWidget(self.plasma_note)
        self.form_host.addWidget(plasma)

        # Window decoration
        deco = QGroupBox("Window decoration")
        dl = QVBoxLayout(deco)
        row = QHBoxLayout()
        self.deco_combo = QComboBox()
        self.deco_combo.setEditable(True)
        self.deco_combo.setInsertPolicy(QComboBox.NoInsert)
        row.addWidget(QLabel("Decoration:"))
        row.addWidget(self.deco_combo, 1)
        dl.addLayout(row)
        self.deco_preview = WindowPreviewWidget()
        dl.addWidget(self.deco_preview)
        self.form_host.addWidget(deco)

        # VS Code color and icon themes
        vsc = QGroupBox("VS Code")
        vl = QVBoxLayout(vsc)
        row = QHBoxLayout()
        self.vscode_combo = QComboBox()
        self.vscode_combo.setEditable(True)
        self.vscode_combo.setInsertPolicy(QComboBox.NoInsert)
        row.addWidget(QLabel("Color theme:"))
        row.addWidget(self.vscode_combo, 1)
        vl.addLayout(row)
        row = QHBoxLayout()
        self.vscode_icon_combo = QComboBox()
        self.vscode_icon_combo.setEditable(True)
        self.vscode_icon_combo.setInsertPolicy(QComboBox.NoInsert)
        row.addWidget(QLabel("Icon theme:"))
        row.addWidget(self.vscode_icon_combo, 1)
        vl.addLayout(row)
        self.vscode_note = QLabel(vscode_note())
        self.vscode_note.setWordWrap(True)
        self.vscode_note.setStyleSheet("color: palette(mid);")
        vl.addWidget(self.vscode_note)
        self.form_host.addWidget(vsc)

        # Konsole color scheme
        kon = QGroupBox("Konsole")
        kl = QVBoxLayout(kon)
        row = QHBoxLayout()
        self.konsole_combo = QComboBox()
        self.konsole_combo.setEditable(False)
        row.addWidget(QLabel("Color scheme:"))
        row.addWidget(self.konsole_combo, 1)
        kl.addLayout(row)
        self.konsole_preview = KonsolePreviewWidget()
        kl.addWidget(self.konsole_preview)
        self.konsole_note = QLabel(konsole_note())
        self.konsole_note.setWordWrap(True)
        self.konsole_note.setStyleSheet("color: palette(mid);")
        kl.addWidget(self.konsole_note)
        self.form_host.addWidget(kon)

        # Spicetify theme
        sp = QGroupBox("Spicetify")
        spl = QVBoxLayout(sp)
        row = QHBoxLayout()
        self.spicetify_combo = QComboBox()
        self.spicetify_combo.setEditable(False)
        row.addWidget(QLabel("Color scheme:"))
        row.addWidget(self.spicetify_combo, 1)
        spl.addLayout(row)
        self.spicetify_note = QLabel("Sets color_scheme and runs spicetify apply when the profile is applied.")
        self.spicetify_note.setWordWrap(True)
        self.spicetify_note.setStyleSheet("color: palette(mid);")
        spl.addWidget(self.spicetify_note)
        self.form_host.addWidget(sp)

        # Obsidian (optional, per profile)
        obs = QGroupBox("Obsidian")
        ol = QVBoxLayout(obs)
        row = QHBoxLayout()
        self.obsidian_vault_edit = QLineEdit()
        self.obsidian_vault_edit.setPlaceholderText("/path/to/obsidian/vault")
        self.obsidian_vault_browse = QPushButton("Browse…")
        row.addWidget(QLabel("Vault:"))
        row.addWidget(self.obsidian_vault_edit, 1)
        row.addWidget(self.obsidian_vault_browse)
        ol.addLayout(row)
        row = QHBoxLayout()
        self.obsidian_swatch = QPushButton()
        self.obsidian_swatch.setFixedSize(34, 24)
        self.obsidian_swatch.setToolTip("Pick accent color")
        self.obsidian_color_edit = QLineEdit()
        self.obsidian_color_edit.setPlaceholderText("#7C5CFF")
        self.obsidian_color_edit.setMaximumWidth(140)
        row.addWidget(QLabel("Accent color:"))
        row.addWidget(self.obsidian_swatch)
        row.addWidget(self.obsidian_color_edit)
        row.addStretch(1)
        ol.addLayout(row)
        self.obsidian_hint = QLabel("")
        self.obsidian_hint.setWordWrap(True)
        ol.addWidget(self.obsidian_hint)
        self.form_host.addWidget(obs)

        self.form_host.addStretch(1)

        # status
        self.status = QLabel("")
        self.status.setStyleSheet("color: palette(mid);")
        root.addWidget(self.status)

        # wiring
        self.reload_btn.clicked.connect(self.reload_profiles)
        self.save_btn.clicked.connect(self.save_profiles)
        self.new_btn.clicked.connect(self.new_profile)
        self.duplicate_btn.clicked.connect(self.duplicate_profile)
        self.remove_btn.clicked.connect(self.remove_profile)
        self.list.currentRowChanged.connect(self.on_select)
        self.wallpaper_browse.clicked.connect(self.browse_wallpaper)
        self.obsidian_vault_browse.clicked.connect(self.browse_obsidian_vault)
        self.obsidian_swatch.clicked.connect(self.pick_obsidian_color)

        for w in [self.name_edit, self.wallpaper_edit, self.obsidian_vault_edit, self.obsidian_color_edit]:
            w.textChanged.connect(self.on_field_changed)
        for w in [self.color_combo, self.icon_combo, self.appstyle_combo, self.plasma_combo, self.deco_combo, self.vscode_combo, self.vscode_icon_combo, self.konsole_combo, self.spicetify_combo]:
            w.currentTextChanged.connect(self.on_field_changed)
            w.editTextChanged.connect(self.on_field_changed)
        self.konsole_combo.currentTextChanged.connect(self.update_konsole_preview)

        self.wallpaper_edit.textChanged.connect(self.update_wallpaper_preview)
        self.color_combo.currentTextChanged.connect(self.update_color_preview)
        self.icon_combo.currentTextChanged.connect(self.update_icon_preview)
        self.deco_combo.currentTextChanged.connect(self.update_deco_preview)
        self.obsidian_vault_edit.textChanged.connect(self.update_obsidian_preview)
        self.obsidian_color_edit.textChanged.connect(self.update_obsidian_preview)

        self.populate_options()
        self.load_profiles()

    def _make_widget_preview(self):
        box = QFrame()
        box.setFrameShape(QFrame.StyledPanel)
        l = QHBoxLayout(box)
        l.setContentsMargins(8, 8, 8, 8)
        l.setSpacing(8)
        b1 = QPushButton("Button")
        b2 = QPushButton("Disabled")
        b2.setEnabled(False)
        le = QLineEdit("Text input")
        le.setMaximumWidth(180)
        from PySide6.QtWidgets import QCheckBox
        cb = QCheckBox("Option")
        cb.setChecked(True)
        l.addWidget(b1)
        l.addWidget(b2)
        l.addWidget(le)
        l.addWidget(cb)
        l.addStretch(1)
        return box

    def set_status(self, msg):
        self.status.setText(msg)

    def mark_dirty(self, dirty=True):
        self.dirty = dirty
        title = APP_TITLE + (" *" if dirty else "")
        self.setWindowTitle(title)

    def populate_options(self):
        self.loading = True
        def fill(combo, items, placeholder="(custom)"):
            combo.blockSignals(True)
            combo.clear()
            combo.addItem("")  # empty = not set
            for it in items:
                combo.addItem(it)
            combo.blockSignals(False)
        fill(self.color_combo, list_color_schemes())
        fill(self.icon_combo, list_icon_themes())
        fill(self.plasma_combo, list_plasma_styles())
        fill(self.deco_combo, list_window_decorations())
        fill(self.appstyle_combo, list_application_styles())
        fill(self.vscode_combo, list_vscode_themes())
        fill(self.vscode_icon_combo, list_vscode_icon_themes())
        fill(self.konsole_combo, list_konsole_schemes())
        fill(self.spicetify_combo, SPICETIFY_THEMES)
        self._konsole_missing_value = ""
        self.loading = False

    def load_profiles(self):
        self.path_label.setText(str(self.config_path))
        self.profiles = []
        self.list.clear()
        created = False
        if not self.config_path.exists():
            try:
                self.config_path.parent.mkdir(parents=True, exist_ok=True)
                self.config_path.write_text(json.dumps(default_profiles(), indent=2, ensure_ascii=False) + "\n")
                created = True
            except Exception as e:
                QMessageBox.critical(self, "Error creating config", f"Could not create default config:\n{e}")
                self.set_status("Error creating default config.")
                self._reset_form_state()
                return
        try:
            data = json.loads(self.config_path.read_text())
            if not isinstance(data, list):
                raise ValueError("JSON root must be a list of profiles")
            for item in data:
                if isinstance(item, dict):
                    self.profiles.append(item)
        except Exception as e:
            QMessageBox.critical(self, "Error loading config", f"Could not read config:\n{e}")
            self.set_status("Error loading config.")
            self._reset_form_state()
            return
        for i, p in enumerate(self.profiles):
            name = str(p.get("name") or p.get("wallpaper") or f"Profile {i+1}")
            QListWidgetItem(name, self.list)
        if self.profiles:
            self.list.setCurrentRow(0)
        else:
            self.current_index = -1
            self.clear_form()
        self.mark_dirty(False)
        if created:
            self.set_status(f"Created default config with {len(self.profiles)} profile(s): {self.config_path}")
        else:
            self.set_status(f"Loaded {len(self.profiles)} profile(s).")
        self.update_previews()

    def reload_profiles(self):
        if self.dirty:
            res = QMessageBox.question(
                self,
                "Unsaved changes",
                "Reloading discards unsaved changes. Continue?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if res != QMessageBox.Yes:
                return
        self.load_profiles()

    def _reset_form_state(self):
        self.current_index = -1
        self.clear_form()
        self.update_previews()
        self.mark_dirty(False)

    def _drop_missing_combo_value(self, combo, attr):
        value = getattr(self, attr)
        if value:
            idx = combo.findText(value)
            if idx >= 0:
                combo.removeItem(idx)
            setattr(self, attr, "")

    def clear_form(self):
        self.loading = True
        self.name_edit.clear()
        self.wallpaper_edit.clear()
        self.obsidian_vault_edit.clear()
        self.obsidian_color_edit.clear()
        self._drop_missing_combo_value(self.konsole_combo, "_konsole_missing_value")
        self._drop_missing_combo_value(self.spicetify_combo, "_spicetify_missing_value")
        for combo in [self.color_combo, self.icon_combo, self.appstyle_combo, self.plasma_combo, self.deco_combo, self.vscode_combo, self.vscode_icon_combo, self.konsole_combo, self.spicetify_combo]:
            combo.setCurrentIndex(0)
            combo.setEditText("")
        self.loading = False

    def on_select(self, row):
        if row < 0 or row >= len(self.profiles):
            self.current_index = -1
            self.clear_form()
            self.update_previews()
            return
        self.current_index = row
        p = self.profiles[row]
        self.loading = True
        self.name_edit.setText(str(p.get("name", "")))
        self.wallpaper_edit.setText(str(p.get("wallpaper", "")))
        self._set_combo(self.color_combo, clean_list_entry(str(p.get("colorScheme", ""))))
        self._set_combo(self.icon_combo, str(p.get("iconTheme", "")))
        self._set_combo(self.appstyle_combo, str(p.get("applicationStyle", "")))
        self._set_combo(self.plasma_combo, clean_list_entry(str(p.get("plasmaStyle", ""))))
        self._set_combo(self.deco_combo, str(p.get("windowDecoration", "")))
        self._set_combo(self.vscode_combo, str(p.get("vscodeColorTheme", "")))
        self._set_combo(self.vscode_icon_combo, str(p.get("vscodeIconTheme", "")))
        self._set_fixed_combo(self.konsole_combo, str(p.get("konsoleColorScheme", "")), "_konsole_missing_value")
        self._set_fixed_combo(self.spicetify_combo, str(p.get("spicetifyColorScheme", "")), "_spicetify_missing_value")
        self.obsidian_vault_edit.setText(str(p.get("obsidianVault", "")))
        self.obsidian_color_edit.setText(str(p.get("obsidianAccentColor", "")))
        self.loading = False
        self.update_previews()

    def _set_fixed_combo(self, combo, value, attr):
        """Set a non-editable combo, keeping an unlisted value from the profile.

        A scheme that was deleted from disk (or an unknown Spicetify theme)
        stays selectable so that edits to other fields do not drop the saved
        value. It is removed again when another profile is loaded.
        """
        self._drop_missing_combo_value(combo, attr)
        if value and combo.findText(value) < 0:
            combo.addItem(value)
            setattr(self, attr, value)
        self._set_combo(combo, value)

    def _set_combo(self, combo, value):
        if not value:
            combo.setCurrentIndex(0)
            combo.setEditText("")
            return
        idx = combo.findText(value)
        if idx >= 0:
            combo.setCurrentIndex(idx)
        elif combo.isEditable():
            combo.setEditText(value)
        else:
            combo.setCurrentIndex(0)

    def on_field_changed(self, *args):
        if self.loading or self.current_index < 0:
            return
        self.apply_form_to_current()
        self.mark_dirty(True)

    def apply_form_to_current(self):
        if self.current_index < 0 or self.current_index >= len(self.profiles):
            return
        p = self.profiles[self.current_index]
        def set_or_del(key, value):
            value = value.strip()
            if value:
                p[key] = value
            else:
                # keep key removal clean
                if key in p:
                    del p[key]
        set_or_del("name", self.name_edit.text())
        set_or_del("wallpaper", self.wallpaper_edit.text())
        set_or_del("colorScheme", self.color_combo.currentText())
        set_or_del("iconTheme", self.icon_combo.currentText())
        set_or_del("applicationStyle", self.appstyle_combo.currentText())
        set_or_del("plasmaStyle", self.plasma_combo.currentText())
        set_or_del("windowDecoration", self.deco_combo.currentText())
        set_or_del("vscodeColorTheme", self.vscode_combo.currentText())
        set_or_del("vscodeIconTheme", self.vscode_icon_combo.currentText())
        set_or_del("konsoleColorScheme", self.konsole_combo.currentText())
        set_or_del("spicetifyColorScheme", self.spicetify_combo.currentText())
        set_or_del("obsidianVault", self.obsidian_vault_edit.text())
        # Raw value for now; save_profiles() normalizes valid hex and drops
        # invalid hex (warning only, other fields still save).
        set_or_del("obsidianAccentColor", self.obsidian_color_edit.text())
        # update list label
        item = self.list.item(self.current_index)
        if item:
            name = p.get("name") or p.get("wallpaper") or f"Profile {self.current_index+1}"
            item.setText(str(name))

    def update_previews(self):
        self.update_wallpaper_preview()
        self.update_color_preview()
        self.update_icon_preview()
        self.update_deco_preview()
        self.update_konsole_preview()
        self.update_obsidian_preview()

    def update_wallpaper_preview(self):
        path = expand_home(self.wallpaper_edit.text().strip())
        if path and os.path.isfile(path):
            pix = QPixmap(path)
        elif self.sample_image and os.path.isfile(self.sample_image):
            pix = QPixmap(self.sample_image)
        else:
            pix = QPixmap()
        if not pix.isNull():
            self.wallpaper_preview.setPixmap(pix.scaled(self.wallpaper_preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
            self.wallpaper_preview.setText("")
        else:
            self.wallpaper_preview.setPixmap(QPixmap())
            self.wallpaper_preview.setText("No preview available")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # rescale wallpaper preview
        self.update_wallpaper_preview()

    def update_color_preview(self):
        self.color_preview.set_scheme(self.color_combo.currentText().strip())

    def update_icon_preview(self):
        self.icon_preview.set_theme(self.icon_combo.currentText().strip())

    def update_konsole_preview(self):
        name = self.konsole_combo.currentText().strip()
        self.konsole_preview.set_scheme(name)
        if name and name == self._konsole_missing_value:
            self.konsole_note.setText(f"Warning: '{name}' is not installed in {KONSOLE_DIR} ({name}.colorscheme is missing). The saved value is kept in the profile; pick an installed scheme to replace it.")
            self.konsole_note.setStyleSheet("color: #b7791f;")
        else:
            self.konsole_note.setText(konsole_note())
            self.konsole_note.setStyleSheet("color: palette(mid);")

    def update_deco_preview(self):
        wp = expand_home(self.wallpaper_edit.text().strip())
        self.deco_preview.set_wallpaper(wp)
        self.deco_preview.set_decoration(self.deco_combo.currentText().strip() or "org.kde.breeze")

    def browse_wallpaper(self):
        start = expand_home(self.wallpaper_edit.text().strip()) or str(Path.home())
        path, _ = QFileDialog.getOpenFileName(self, "Select wallpaper", start, "Images (*.png *.jpg *.jpeg *.webp *.bmp);;All files (*)")
        if path:
            self.wallpaper_edit.setText(path)

    def browse_obsidian_vault(self):
        start = expand_home(self.obsidian_vault_edit.text().strip()) or str(Path.home())
        path = QFileDialog.getExistingDirectory(self, "Select Obsidian vault", start)
        if path:
            self.obsidian_vault_edit.setText(path)

    def pick_obsidian_color(self):
        current = normalize_hex(self.obsidian_color_edit.text()) or "#7C5CFF"
        color = QColorDialog.getColor(QColor(current), self, "Pick Obsidian accent color")
        if color.isValid():
            self.obsidian_color_edit.setText(color.name().upper())

    def update_obsidian_preview(self):
        raw = self.obsidian_color_edit.text().strip()
        norm = normalize_hex(raw)
        if norm:
            self.obsidian_swatch.setStyleSheet(
                f"background-color: {norm}; border: 1px solid palette(mid); border-radius: 3px;"
            )
        elif raw:
            self.obsidian_swatch.setStyleSheet(
                "background-color: transparent; border: 1px solid #c0392b; border-radius: 3px;"
            )
        else:
            self.obsidian_swatch.setStyleSheet(
                "background-color: transparent; border: 1px solid palette(mid); border-radius: 3px;"
            )

        vault_raw = self.obsidian_vault_edit.text().strip()
        hint = self.obsidian_hint
        if raw and not norm:
            hint.setText("Invalid hex color (use #RRGGBB, e.g. #7C5CFF). It will not be saved; other fields save normally.")
            hint.setStyleSheet("color: #c0392b;")
        elif vault_raw:
            vault = Path(expand_home(vault_raw))
            if not vault.is_dir():
                hint.setText("Warning: vault folder does not exist. On apply, accentColor will only be set if the folder exists.")
                hint.setStyleSheet("color: #b7791f;")
            elif not (vault / ".obsidian").is_dir():
                hint.setText("Note: no .obsidian folder found here yet; it (and appearance.json) will be created on apply.")
                hint.setStyleSheet("color: palette(mid);")
            else:
                hint.setText(f"Will set accentColor in {vault / '.obsidian' / 'appearance.json'}")
                hint.setStyleSheet("color: palette(mid);")
        else:
            hint.setText("Optional: set vault + accent color to change this profile's Obsidian accent color.")
            hint.setStyleSheet("color: palette(mid);")

    def new_profile(self):
        # create a fresh profile using sample image if available
        p = {
            "name": f"New Profile {len(self.profiles) + 1}",
            "wallpaper": self.sample_image or "",
            "colorScheme": "BreezeDark",
            "iconTheme": "breeze-dark",
            "applicationStyle": "Breeze",
            "plasmaStyle": "breeze-dark",
            "windowDecoration": "org.kde.breeze",
        }
        self.profiles.append(p)
        item = QListWidgetItem(p["name"])
        self.list.addItem(item)
        self.list.setCurrentRow(len(self.profiles) - 1)
        self.mark_dirty(True)
        self.set_status("New profile created (not saved yet).")

    def duplicate_profile(self):
        row = self.current_index
        if row < 0 or row >= len(self.profiles):
            self.set_status("Select a profile to duplicate.")
            return
        self.apply_form_to_current()
        import copy
        p = copy.deepcopy(self.profiles[row])
        base = str(p.get("name") or "Profile").strip() or "Profile"
        # "One (copy)" duplicated again becomes "One (copy 2)", not nested copies.
        base = re.sub(r"\s*\(copy( \d+)?\)$", "", base).strip() or "Profile"
        existing = {str(x.get("name", "")) for x in self.profiles}
        name = f"{base} (copy)"
        n = 2
        while name in existing:
            name = f"{base} (copy {n})"
            n += 1
        p["name"] = name
        self.profiles.insert(row + 1, p)
        self.list.insertItem(row + 1, QListWidgetItem(name))
        self.list.setCurrentRow(row + 1)
        self.mark_dirty(True)
        self.set_status(f"Profile duplicated as '{name}' (not saved yet).")

    def remove_profile(self):
        row = self.current_index
        if row < 0 or row >= len(self.profiles):
            return
        name = self.profiles[row].get("name", "this profile")
        res = QMessageBox.question(self, "Remove profile", f"Remove '{name}'?")
        if res != QMessageBox.Yes:
            return
        del self.profiles[row]
        self.list.takeItem(row)
        self.mark_dirty(True)
        if self.profiles:
            self.list.setCurrentRow(min(row, len(self.profiles) - 1))
        else:
            self.current_index = -1
            self.clear_form()
            self.update_previews()
        self.set_status("Profile removed (not saved yet).")

    def validation_warnings(self):
        warnings = []
        checks = [
            ("colorScheme", "color scheme", set(list_color_schemes())),
            ("iconTheme", "icon theme", set(list_icon_themes())),
            ("applicationStyle", "application style", set(list_application_styles())),
            ("plasmaStyle", "Plasma style", set(list_plasma_styles())),
            ("windowDecoration", "window decoration", set(list_window_decorations())),
            ("konsoleColorScheme", "Konsole color scheme", set(list_konsole_schemes())),
            ("vscodeColorTheme", "VS Code color theme", set(list_vscode_themes())),
            ("vscodeIconTheme", "VS Code icon theme", set(list_vscode_icon_themes())),
            ("spicetifyColorScheme", "Spicetify color scheme", set(SPICETIFY_THEMES)),
        ]
        for i, p in enumerate(self.profiles):
            label = str(p.get("name") or p.get("wallpaper") or f"Profile {i+1}")
            if not any(str(v).strip() for k, v in p.items()
                       if k != "name" and not isinstance(v, (dict, list))):
                warnings.append(f"{label}: profile has no settings")
            wp = expand_home(str(p.get("wallpaper", "")).strip())
            if wp and not os.path.isfile(wp):
                warnings.append(f"{label}: wallpaper file not found: {wp}")
            for key, title, valid in checks:
                val = str(p.get(key, "")).strip()
                if val and valid and val not in valid:
                    warnings.append(f"{label}: {title} not found in installed list: {val}")
            vault = expand_home(str(p.get("obsidianVault", "")).strip())
            if vault and not Path(vault).is_dir():
                warnings.append(f"{label}: Obsidian vault folder not found: {vault}")
        return warnings

    def save_profiles(self):
        # apply current form state
        if self.current_index >= 0:
            self.apply_form_to_current()
        # Normalize valid Obsidian hex to #RRGGBB; drop invalid hex with a
        # warning (per spec: warn only, other fields still save).
        invalid_obsidian = []
        for i, p in enumerate(self.profiles):
            # Strip "(current)"/"(... atual)" annotations that older editor
            # versions saved literally into colorScheme/plasmaStyle.
            for _key in ("colorScheme", "plasmaStyle"):
                if _key in p:
                    _cleaned = clean_list_entry(str(p.get(_key, "")))
                    if _cleaned:
                        p[_key] = _cleaned
                    else:
                        del p[_key]
            if "obsidianAccentColor" in p:
                raw = str(p.get("obsidianAccentColor", "")).strip()
                if not raw:
                    del p["obsidianAccentColor"]
                    continue
                norm = normalize_hex(raw)
                if norm:
                    p["obsidianAccentColor"] = norm
                else:
                    invalid_obsidian.append((p.get("name") or f"Profile {i+1}", raw))
                    del p["obsidianAccentColor"]
        warnings = self.validation_warnings()
        if warnings:
            details = "\n".join("• " + w for w in warnings)
            res = QMessageBox.warning(
                self,
                "Profile validation",
                "Some saved values may not work when applied:\n\n" + details + "\n\nSave anyway?",
                QMessageBox.Save | QMessageBox.Cancel,
                QMessageBox.Cancel,
            )
            if res != QMessageBox.Save:
                self.set_status("Save cancelled: fix the validation warnings first.")
                return
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.config_path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(self.profiles, indent=2, ensure_ascii=False) + "\n")
            tmp.replace(self.config_path)
            self.mark_dirty(False)
            self.set_status(f"Saved {len(self.profiles)} profile(s) to {self.config_path}")
            if invalid_obsidian:
                details = "\n".join(f"• {name}: {raw!r}" for name, raw in invalid_obsidian)
                QMessageBox.warning(
                    self, "Invalid Obsidian accent color",
                    "These accent colors are not valid hex (#RRGGBB) and were not saved:\n\n" + details
                    + "\n\nAll other fields were saved normally.",
                )
                self.set_status(f"Saved {len(self.profiles)} profile(s); invalid Obsidian hex omitted (see warning).")
                # reflect sanitized state in the form
                if self.current_index >= 0:
                    self.on_select(self.current_index)
        except Exception as e:
            QMessageBox.critical(self, "Error saving config", f"Could not save config:\n{e}")

    def closeEvent(self, event):
        if not self.dirty:
            event.accept()
            return
        res = QMessageBox.question(
            self,
            "Unsaved changes",
            "You have unsaved changes. Save before closing?",
            QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
            QMessageBox.Yes,
        )
        if res == QMessageBox.Cancel:
            event.ignore()
            return
        if res == QMessageBox.Yes:
            self.save_profiles()
            if self.dirty:  # save failed
                event.ignore()
                return
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    app.setOrganizationName("desktop-theme-switcher")
    # prefer breeze icon theme if available
    if QIcon.themeName() in ("", "hicolor"):
        QIcon.setThemeName("breeze")
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
