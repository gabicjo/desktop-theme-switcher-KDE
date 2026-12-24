import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import QtCore
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as P5Support
import org.kde.plasma.components as PlasmaComponents3
import org.kde.kirigami as Kirigami

import "apply.js" as Apply

PlasmoidItem {
    id: root

    // Config
    readonly property string defaultConfigPath: {
        var home = StandardPaths.writableLocation(StandardPaths.HomeLocation).toString();
        if (home.indexOf("file://") === 0) home = home.substring(7);
        return home + "/.config/desktop-theme-switcher/profiles.json";
    }
    function resolvePath(p) {
        var s = String(p || "");
        if (s.indexOf("~/") === 0) {
            var home = StandardPaths.writableLocation(StandardPaths.HomeLocation).toString();
            if (home.indexOf("file://") === 0) home = home.substring(7);
            return home + s.substring(1);
        }
        return s;
    }
    readonly property string configPath: resolvePath((Plasmoid.configuration.configPath && Plasmoid.configuration.configPath.length > 0)
        ? Plasmoid.configuration.configPath
        : defaultConfigPath)
    readonly property string editorPath: resolvePath(Plasmoid.configuration.editorPath || "")

    property var profiles: []
    property int activeIndex: -1
    property string statusMessage: ""
    property bool busy: false
    property var commandQueue: []
    property int commandTotal: 0
    property int commandDone: 0
    // Persistent record of failed steps. The transient statusMessage is
    // overwritten by the next step, so failures also go here and stay
    // visible in the popup until dismissed or a new apply starts.
    property var stepErrors: []
    property string currentKey: ""
    property string currentProfileName: ""

    preferredRepresentation: compactRepresentation
    compactRepresentation: compactComponent
    fullRepresentation: fullComponent

    function log(msg) {
        statusMessage = msg;
        console.log("[desktop-theme-switcher]", msg);
    }

    function clearErrors() {
        stepErrors = [];
    }

    function addError(key, exitCode, detail) {
        var d = String(detail || "").trim();
        if (d.length > 600) d = d.substring(0, 600) + "…";
        var arr = stepErrors.slice();
        arr.push({
            "key": key || "step",
            "exitCode": exitCode,
            "detail": d,
            "profile": currentProfileName
        });
        stepErrors = arr;
    }

    function stepLabel(key) {
        switch (key) {
        case "wallpaper-desktop": return i18n("Wallpaper (desktop)");
        case "wallpaper-lockscreen": return i18n("Wallpaper (lock screen)");
        case "colorScheme": return i18n("Color scheme");
        case "iconTheme": return i18n("Icon theme");
        case "applicationStyle": return i18n("Application style");
        case "plasmaStyle": return i18n("Plasma style");
        case "windowDecoration": return i18n("Window decoration");
        case "vscodeTheme": return i18n("VS Code theme");
        case "vscodeIconTheme": return i18n("VS Code icon theme");
        case "konsoleColorScheme": return i18n("Konsole color scheme");
        case "spicetifyTheme": return i18n("Spicetify theme");
        case "obsidianAccent": return i18n("Obsidian accent color");
        case "editor": return i18n("Profile editor");
        case "config": return i18n("Config file");
        default: return key;
        }
    }

    function loadProfiles() {
        clearErrors();
        statusMessage = i18n("Loading profiles…");
        var path = configPath;
        var slash = path.lastIndexOf("/");
        var dir = slash > 0 ? path.substring(0, slash) : (slash === 0 ? "/" : ".");
        var q = Apply.shellQuote(path);
        var qdir = Apply.shellQuote(dir);
        var seed = Apply.shellQuote(JSON.stringify(Apply.defaultProfiles(), null, 2) + "\n");
        // Create a starter config when the file is missing, then print it.
        // Read file via executable DataSource (Plasma 6 / plasma5support)
        var cmd = "if [ ! -f " + q + " ]; then mkdir -p " + qdir +
            " && printf '%s' " + seed + " > " + q + "; fi; cat " + q;
        readSource.connectSource(cmd);
    }

    function expandHome(p) {
        var s = String(p || "");
        if (s.indexOf("~/") === 0) {
            var home = StandardPaths.writableLocation(StandardPaths.HomeLocation).toString();
            if (home.indexOf("file://") === 0) home = home.substring(7);
            return home + s.substring(1);
        }
        return s;
    }

    function normalizeProfile(p) {
        var out = {};
        for (var k in p) {
            if (!p.hasOwnProperty(k)) continue;
            out[k] = p[k];
        }
        if (out.wallpaper) out.wallpaper = expandHome(out.wallpaper);
        if (out.wallpaperPath) out.wallpaperPath = expandHome(out.wallpaperPath);
        if (out.obsidianVault) out.obsidianVault = expandHome(out.obsidianVault);
        // Ensure a name exists for display
        if (!out.name || String(out.name).length === 0) {
            var wp = out.wallpaper ? String(out.wallpaper) : "";
            if (wp.length > 0) {
                var parts = wp.split("/");
                out.name = parts[parts.length - 1];
            }
        }
        return out;
    }

    function parseProfiles(text) {
        var data = JSON.parse(text);
        if (!Array.isArray(data)) {
            throw new Error("Profiles JSON must be an array");
        }
        var cleaned = [];
        for (var i = 0; i < data.length; i++) {
            if (data[i] && typeof data[i] === "object") {
                cleaned.push(normalizeProfile(data[i]));
            }
        }
        profiles = cleaned;
        if (activeIndex >= profiles.length) activeIndex = -1;
        log(i18n("Loaded %1 profile(s)", profiles.length));
    }

    function applyProfile(index, profile) {
        if (!profile || busy) return;
        var cmds = Apply.commandsForProfile(profile);
        if (cmds.length === 0) {
            log(i18n("Profile has no applicable fields."));
            return;
        }
        activeIndex = index;
        currentProfileName = profile.name || ("#" + (index + 1));
        clearErrors();
        commandQueue = cmds;
        commandTotal = cmds.length;
        commandDone = 0;
        busy = true;
        log(i18n("Applying \"%1\"…", profile.name || ("#" + (index + 1))));
        runNextCommand();
    }

    function openEditor() {
        // Opens the GUI editor to create/edit profiles.
        // Search order:
        //  1) explicit editorPath from widget settings
        //  2) ~/.local/bin/desktop-theme-switcher-editor (plasmashell PATH may miss ~/.local/bin)
        //  3) desktop-theme-switcher-editor found in PATH
        //  4) repo-local theme-editor/run.sh relative to this file (dev mode)
        // Errors are logged to /tmp/desktop-theme-switcher-editor.log for debugging.
        var script = Qt.resolvedUrl("../../../theme-editor/run.sh").toString();
        if (script.indexOf("file://") === 0) script = script.substring(7);
        var home = StandardPaths.writableLocation(StandardPaths.HomeLocation).toString();
        if (home.indexOf("file://") === 0) home = home.substring(7);
        var localBin = home + "/.local/bin/desktop-theme-switcher-editor";
        var cfg = Apply.shellQuote(configPath);
        var logFile = Apply.shellQuote("/tmp/desktop-theme-switcher-editor.log");

        var parts = [];
        parts.push("export DTS_CONFIG=" + cfg);
        parts.push("LOG=" + logFile);
        parts.push(": > $LOG 2>/dev/null || true");
        // Launch fully detached (new session via setsid, no stdin) so the GUI
        // survives the DataSource disconnecting / shell exiting. A plain
        // "&" launch can be killed with its process group before the window
        // maps -- that was making the widget report success with no window.
        function tryCmd(exec) {
            return "setsid " + exec + " </dev/null >>$LOG 2>&1 & echo launched:$!";
        }
        var conds = [];
        if (editorPath && editorPath.length > 0) {
            conds.push("[ -x " + Apply.shellQuote(editorPath) + " ] && { " + tryCmd(Apply.shellQuote(editorPath)) + "; exit 0; }");
            conds.push("[ -f " + Apply.shellQuote(editorPath) + " ] && { setsid python3 " + Apply.shellQuote(editorPath) + " </dev/null >>$LOG 2>&1 & echo launched:$!; exit 0; }");
        }
        conds.push("[ -x " + Apply.shellQuote(localBin) + " ] && { " + tryCmd(Apply.shellQuote(localBin)) + "; exit 0; }");
        conds.push("command -v desktop-theme-switcher-editor >/dev/null 2>&1 && { setsid desktop-theme-switcher-editor </dev/null >>$LOG 2>&1 & echo launched:$!; exit 0; }");
        conds.push("[ -x " + Apply.shellQuote(script) + " ] && { " + tryCmd(Apply.shellQuote(script)) + "; exit 0; }");
        conds.push("echo 'editor not found (tried editorPath, ~/.local/bin, PATH, repo)' >>$LOG; echo not-found >&2; exit 127");
        var cmd = parts.join("; ") + "; " + conds.join("; ");
        launchSource.connectSource(cmd);
        log(i18n("Opening profile editor…"));
    }

    function runNextCommand() {
        if (commandQueue.length === 0) {
            busy = false;
            currentKey = "";
            if (stepErrors.length > 0) {
                log(i18n("Finished with %1 error(s) — see details below.", stepErrors.length));
            } else {
                log(i18n("Applied profile (%1 step(s)).", commandTotal));
            }
            return;
        }
        var next = commandQueue.shift();
        currentKey = next.key || "";
        execSource.connectSource(next.cmd);
    }

    // Reads the config file
    P5Support.DataSource {
        id: readSource
        engine: "executable"
        connectedSources: []
        onNewData: function(sourceName, data) {
            var stdout = data["stdout"] || "";
            var stderr = data["stderr"] || "";
            var exitCode = data["exit code"];
            disconnectSource(sourceName);
            if (exitCode !== 0 && stdout.length === 0) {
                profiles = [];
                activeIndex = -1;
                var detail = (stderr || "").trim() || i18n("Could not read %1", root.configPath);
                addError("config", exitCode, detail);
                log(i18n("Could not read config: %1", detail));
                return;
            }
            try {
                root.parseProfiles(stdout);
            } catch (e) {
                profiles = [];
                activeIndex = -1;
                addError("config", -1, e.message);
                log(i18n("Invalid JSON: %1", e.message));
            }
        }
    }

    // Executes apply commands sequentially
    P5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: []
        onNewData: function(sourceName, data) {
            var stderr = data["stderr"] || "";
            var stdout = data["stdout"] || "";
            var exitCode = data["exit code"];
            var key = currentKey;
            disconnectSource(sourceName);
            commandDone = commandDone + 1;
            if (exitCode !== 0) {
                console.log("[desktop-theme-switcher] command failed:", exitCode, stderr, "cmd:", sourceName);
                var detail = String(stderr).trim() || String(stdout).trim() || i18n("(no output)");
                addError(key, exitCode, detail);
                statusMessage = i18n("Step %1/%2 failed (continuing)…", commandDone, commandTotal);
            } else {
                statusMessage = i18n("Applied %1/%2…", commandDone, commandTotal);
            }
            // Continue even on failure so one bad field doesn't block others.
            root.runNextCommand();
        }
    }

    // Launches external helper commands (editor etc.)
    P5Support.DataSource {
        id: launchSource
        engine: "executable"
        connectedSources: []
        onNewData: function(sourceName, data) {
            var exitCode = data["exit code"];
            var stderr = (data["stderr"] || "").trim();
            var stdout = (data["stdout"] || "").trim();
            disconnectSource(sourceName);
            if (exitCode !== 0) {
                console.log("[desktop-theme-switcher] launch failed:", exitCode, stderr, stdout, "cmd:", sourceName);
                var msg;
                if (exitCode === 127) {
                    msg = i18n("Editor not found. Set its path in widget Settings (Configure) or create ~/.local/bin/desktop-theme-switcher-editor. Details: /tmp/desktop-theme-switcher-editor.log");
                } else {
                    msg = i18n("Could not open editor (exit %1). Details: /tmp/desktop-theme-switcher-editor.log", exitCode);
                }
                addError("editor", exitCode, stderr || stdout || msg);
                root.log(msg);
            } else if (stdout.indexOf("launched") === 0) {
                root.log(i18n("Editor opened."));
            }
        }
    }

    Component.onCompleted: loadProfiles()

    Component {
        id: compactComponent
        Kirigami.Icon {
            id: compactIcon
            source: "preferences-desktop-theme-global"
            active: compactMouse.containsMouse || compactIcon.activeFocus
            activeFocusOnTab: true
            Accessible.role: Accessible.Button
            Accessible.name: i18n("Desktop Theme Switcher")
            Keys.onPressed: function(event) {
                if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space) {
                    root.expanded = !root.expanded;
                    event.accepted = true;
                }
            }

            MouseArea {
                id: compactMouse
                anchors.fill: parent
                hoverEnabled: true
                onClicked: {
                    compactIcon.forceActiveFocus();
                    root.expanded = !root.expanded;
                }
            }
        }
    }

    Component {
        id: fullComponent
        ColumnLayout {
            spacing: Kirigami.Units.smallSpacing
            Layout.preferredWidth: 560
            Layout.preferredHeight: root.stepErrors.length > 0 ? 380 : 260
            Layout.minimumWidth: 420
            Layout.minimumHeight: root.stepErrors.length > 0 ? 300 : 220

            RowLayout {
                Layout.fillWidth: true
                Layout.margins: Kirigami.Units.smallSpacing
                spacing: Kirigami.Units.smallSpacing

                PlasmaComponents3.Label {
                    Layout.fillWidth: true
                    text: root.statusMessage || i18n("Ready")
                    elide: Text.ElideRight
                    opacity: 0.85
                }

                PlasmaComponents3.Button {
                    icon.name: "configure"
                    text: i18n("Configure")
                    enabled: !root.busy
                    onClicked: root.openEditor()
                    PlasmaComponents3.ToolTip.text: i18n("Open profile editor")
                    PlasmaComponents3.ToolTip.visible: hovered
                }

                PlasmaComponents3.Button {
                    icon.name: "view-refresh"
                    text: i18n("Reload")
                    enabled: !root.busy
                    onClicked: root.loadProfiles()
                }
            }

            // Persistent error details: failures stay here until dismissed
            // or a new apply/reload starts (the status line alone is
            // overwritten by the next step's progress message).
            Rectangle {
                visible: root.stepErrors.length > 0
                Layout.fillWidth: true
                Layout.leftMargin: Kirigami.Units.smallSpacing
                Layout.rightMargin: Kirigami.Units.smallSpacing
                radius: Kirigami.Units.smallSpacing
                color: Kirigami.Theme.backgroundColor
                border.width: 1
                border.color: Kirigami.Theme.negativeTextColor
                implicitHeight: errorColumn.implicitHeight + Kirigami.Units.smallSpacing * 2

                ColumnLayout {
                    id: errorColumn
                    anchors.fill: parent
                    anchors.margins: Kirigami.Units.smallSpacing
                    spacing: Kirigami.Units.smallSpacing

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.smallSpacing

                        Kirigami.Icon {
                            source: "dialog-error"
                            width: Kirigami.Units.iconSizes.small
                            height: Kirigami.Units.iconSizes.small
                        }

                        PlasmaComponents3.Label {
                            Layout.fillWidth: true
                            text: i18n("Failed steps (%1)", root.stepErrors.length)
                            font.bold: true
                            color: Kirigami.Theme.negativeTextColor
                        }

                        PlasmaComponents3.Button {
                            icon.name: "dialog-close"
                            text: i18n("Dismiss")
                            onClicked: root.clearErrors()
                        }
                    }

                    ListView {
                        id: errorList
                        Layout.fillWidth: true
                        Layout.preferredHeight: Math.min(contentHeight, 120)
                        clip: true
                        model: root.stepErrors
                        boundsBehavior: Flickable.StopAtBounds

                        delegate: Item {
                            width: errorList.width
                            height: errLabel.implicitHeight

                            PlasmaComponents3.Label {
                                id: errLabel
                                anchors.left: parent.left
                                anchors.right: parent.right
                                text: {
                                    var code = (modelData.exitCode !== undefined && modelData.exitCode >= 0)
                                        ? " (exit " + modelData.exitCode + ")" : "";
                                    var det = modelData.detail ? "\n" + modelData.detail : "";
                                    return "• " + root.stepLabel(modelData.key) + code + det;
                                }
                                wrapMode: Text.WordWrap
                                font.pointSize: Kirigami.Theme.smallFont.pointSize
                            }
                        }

                        QQC2.ScrollBar.vertical: QQC2.ScrollBar {
                            policy: QQC2.ScrollBar.AsNeeded
                        }
                    }
                }
            }

            ProfileStrip {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.leftMargin: Kirigami.Units.smallSpacing
                Layout.rightMargin: Kirigami.Units.smallSpacing
                Layout.bottomMargin: Kirigami.Units.smallSpacing
                profiles: root.profiles
                activeIndex: root.activeIndex
                busy: root.busy
                onProfileSelected: function(index, profile) {
                    root.applyProfile(index, profile);
                }
            }

            PlasmaComponents3.Label {
                Layout.fillWidth: true
                Layout.leftMargin: Kirigami.Units.smallSpacing
                Layout.rightMargin: Kirigami.Units.smallSpacing
                Layout.bottomMargin: Kirigami.Units.smallSpacing
                text: i18n("Config: %1", root.configPath)
                elide: Text.ElideMiddle
                opacity: 0.6
                font.pointSize: Kirigami.Theme.smallFont.pointSize
            }
        }
    }
}
