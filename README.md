# Desktop Theme Switcher (KDE Plasma 6)

A Plasma 6 panel widget that applies desktop theme profiles from a JSON config. Click the panel icon to open a horizontal strip of wallpaper previews; click a profile to apply all of its settings.

## What it changes (v1)

- Wallpaper (desktop, all screens/activities) **and** lock screen
- KDE color scheme
- Application style (widget style)
- Plasma style (desktop theme)
- Window decoration
- VS Code color and icon themes (set `workbench.colorTheme` and `workbench.iconTheme` in the `settings.json` of the detected VS Code-family install: VS Code, Code - OSS, Insiders, VSCodium, including Flatpak variants; existing file formatting is kept)
- Konsole color scheme (sets `ColorScheme` in the Konsole default profile from `~/.config/konsolerc` `DefaultProfile`)
- Spicetify color scheme (`spicetify config color_scheme <name>` then `spicetify apply`)
- Icon theme
- Obsidian vault accent color (optional, per profile)

The format is extensible: unknown fields are ignored, and new handlers can be added in `desktop-theme-switcher/contents/ui/apply.js`.

## JSON config

Default path: `~/.config/desktop-theme-switcher/profiles.json`. The widget and the editor create it automatically with two starter profiles (Breeze Dark and Breeze Light) when it does not exist. To start from the example instead, copy it before the first run:

```bash
mkdir -p ~/.config/desktop-theme-switcher
cp profiles.example.json ~/.config/desktop-theme-switcher/profiles.json
```

Schema (list of profiles):

```json
[
  {
    "name": "Night",
    "wallpaper": "/home/youruser/Pictures/wallpapers/night.jpg",
    "colorScheme": "BreezeDark",
    "iconTheme": "kora",
    "applicationStyle": "Breeze",
    "plasmaStyle": "breeze-dark",
    "windowDecoration": "org.kde.breeze",
    "obsidianVault": "/home/youruser/Obsidian/MyVault",
    "obsidianAccentColor": "#7C5CFF"
  }
]
```

Fields:

- `name` (string): label shown in the popup
- `wallpaper` (string, absolute path): used as preview and applied to desktop + lock screen
- `colorScheme` (string): passed to `plasma-apply-colorscheme`
- `iconTheme` (string): written to `kdeglobals` `[Icons] Theme`
- `applicationStyle` (string): written to `kdeglobals` `[KDE] widgetStyle` (e.g. `Breeze`)
- `plasmaStyle` (string): passed to `plasma-apply-desktoptheme`
- `windowDecoration` (string): KWin decoration library (e.g. `org.kde.breeze`), or an Aurorae theme name (e.g. from `~/.local/share/aurorae/themes`)
- `vscodeColorTheme` (string, optional): VS Code color theme label (e.g. `Gruvbox Dark Hard`, `Catppuccin Mocha`). Sets `workbench.colorTheme` in the `settings.json` of the first existing VS Code-family install (VS Code, Code - OSS, Insiders, VSCodium, including Flatpak variants), falling back to `~/.config/Code/User/settings.json` when none exists. Replaces only the value (comments and trailing commas are kept) and creates the file if it does not exist. The editor lists themes from installed extensions in the VS Code-family extension folders (`~/.vscode/extensions`, `~/.vscode-oss/extensions`, Flatpak data folders).
- `vscodeIconTheme` (string, optional): VS Code icon theme id (e.g. `gruvbox-material-icon-theme`). Sets `workbench.iconTheme` in the same `settings.json` the same way. The editor lists ids from installed extensions.
- `konsoleColorScheme` (string, optional): Konsole color scheme name (file stem of `~/.local/share/konsole/<name>.colorscheme`, e.g. `Gruvbox`). The editor only lists installed schemes. Sets `ColorScheme` in the Konsole default profile (path from `DefaultProfile` in `~/.config/konsolerc`, resolved under `~/.local/share/konsole`). The widget refuses schemes whose `.colorscheme` file is missing and stops with an error when `DefaultProfile` is not set.
- `spicetifyColorScheme` (string, optional): Spicetify color scheme. Allowed values: `blue-dark`, `blue-light`, `gray-dark`, `gray-light`, `green-dark`, `green-light`, `orange-dark`, `orange-light`, `purple-dark`, `purple-light`, `red-dark`, `red-light`, `rose-pine`, `rose-pine-moon`, `rose-pine-dawn`, `tokyo-night`. Runs `spicetify config color_scheme <name>` then `spicetify apply`. The editor only lists these themes.
- `obsidianVault` (string, optional): path to an Obsidian vault root
- `obsidianAccentColor` (string, optional): hex accent color (`#RRGGBB`). When both fields are set, applying the profile closes Obsidian if it is running (editing the file while Obsidian is open is lost — Obsidian writes its in-memory appearance back over external edits), sets `accentColor` (and `accentColorFollowTheme: false`) in `<obsidianVault>/.obsidian/appearance.json` (creating the file if missing), preserving all other keys, then reopens Obsidian only if it was running (if it was closed, the next launch picks up the new color). Works with native and Flatpak (`flatpak kill`/`flatpak run`) installs. Invalid hex values are ignored by the widget and omitted by the editor on save (with a warning).

You can change the config path in the widget settings. After editing the JSON, use the **Reload** button in the popup.

## Install (Plasma 6)

From this directory:

```bash
./install.sh
```

The script installs (or upgrades) the widget with `kpackagetool6`, links the editor to `~/.local/bin/desktop-theme-switcher-editor`, and installs a desktop entry. Then add the widget: right-click the panel → *Add Widgets…* → search for **Desktop Theme Switcher**.

To uninstall (your `profiles.json` is kept):

```bash
./uninstall.sh
```

Manual install:

```bash
kpackagetool6 --type Plasma/Applet --install ./desktop-theme-switcher
# to update after changes:
kpackagetool6 --type Plasma/Applet --upgrade ./desktop-theme-switcher
```

## Widget popup buttons

- **Configure**: opens the profile editor (`theme-editor/main.py`) so you can create/edit/remove profiles.
- **Reload**: re-reads the JSON config.

Keyboard: the panel icon and the profile cards can be focused with **Tab**. Press **Enter** or **Space** to open the popup or apply the focused profile.

For the Configure button to find the editor after installing the widget, either run the widget from this repo, run `./install.sh`, or put the editor on your PATH, e.g.:

```bash
ln -sf "$(pwd)/theme-editor/run.sh" ~/.local/bin/desktop-theme-switcher-editor
```

## Notes / troubleshooting

- **Plasma 6 / Wayland**: uses `plasma-apply-wallpaperimage`, `plasma-apply-colorscheme`, `plasma-apply-desktoptheme`, `kwriteconfig6`.
- DBus commands fall back automatically (`qdbus6`/`qdbus`/`qdbus-qt6`/`gdbus`; signals via `dbus-send`/`gdbus`) so it works even when `qdbus6` is not installed.
- Wallpaper is applied via `plasma-apply-wallpaperimage` and also via the Plasma scripting API (all desktops/activities) when available.
- Some changes (icon/app style) may require apps to restart to fully take effect; the widget writes `kdeglobals` and sends reload signals.
- If a step fails while applying a profile, the popup keeps an error panel (**Failed steps**) listing each failed component with its exit code and stderr output, until dismissed or a new apply/reload starts. The status line alone is transient (overwritten by the next step).
- If nothing happens, check logs: `journalctl --user -f` (look for `desktop-theme-switcher`) or run Plasma with `plasmashell --replace` in a terminal to see QML errors. Also confirm the JSON path and that image paths are absolute.
- After updating the code, reinstall/upgrade the widget:
  ```bash
  kpackagetool6 --type Plasma/Applet --upgrade ./desktop-theme-switcher
  # then restart plasmashell if needed:
  systemctl --user restart plasma-plasmashell.service
  ```

## GUI editor

A desktop editor is included at `theme-editor/main.py` (PySide6/Qt, KDE-style layout).

Run it:

```bash
python3 theme-editor/main.py
# or
./theme-editor/run.sh
```

It edits `~/.config/desktop-theme-switcher/profiles.json` by default (or set `DTS_CONFIG=/path/to/profiles.json`).

Features:
- Create / edit / duplicate / remove profiles
- Reload asks before discarding unsaved changes
- Save warns about missing wallpapers, vaults, and themes that are not installed (you can still save)
- Pick wallpaper with a real image preview
- Choose installed Color Scheme / Icon Theme / Plasma Style / Window Decoration / VS Code theme (or type a custom value)
- Choose a Konsole color scheme from `~/.local/share/konsole/*.colorscheme` (installed schemes only)
- Choose a Spicetify color scheme from the available theme list
- Individual previews per element (wallpaper, color palette, icon grid, app-style controls, window-decoration mock, Konsole terminal mock)

Dependency:

```bash
# Arch
sudo pacman -S pyside6
# Debian/Ubuntu
sudo apt install python3-pyside6.qtwidgets python3-pyside6.qtgui python3-pyside6.qtcore
```

## Project layout

```text
desktop-theme-switcher/
  metadata.json
  contents/
    ui/
      main.qml          # panel icon + popup + config loading + command dispatch
      ProfileStrip.qml  # horizontal wallpaper/profile strip
      apply.js          # field -> command mapping (extensible)
    config/
      main.xml
      config.qml
theme-editor/
  main.py               # GUI editor for profiles.json
  run.sh
  desktop-theme-switcher-editor.desktop
  pyproject.toml        # dependencies (PySide6)
profiles.example.json
install.sh              # installs widget, editor launcher and desktop entry
uninstall.sh            # removes them (keeps profiles.json)
packaging/
  build-rpm.sh          # builds the editor RPM (bundles .venv)
  desktop-theme-switcher-editor.spec
```
