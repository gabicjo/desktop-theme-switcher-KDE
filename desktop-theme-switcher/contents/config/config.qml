import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM

KCM.SimpleKCM {
    property alias cfg_configPath: configPathField.text
    property alias cfg_editorPath: editorPathField.text

    Kirigami.FormLayout {
        QQC2.TextField {
            id: configPathField
            Kirigami.FormData.label: i18n("Profiles JSON path:")
            placeholderText: "~/.config/desktop-theme-switcher/profiles.json"
            Layout.fillWidth: true
        }

        QQC2.Label {
            text: i18n("Leave empty to use the default path: ~/.config/desktop-theme-switcher/profiles.json")
            wrapMode: Text.WordWrap
            opacity: 0.7
            Layout.fillWidth: true
        }

        QQC2.TextField {
            id: editorPathField
            Kirigami.FormData.label: i18n("Profile editor path:")
            placeholderText: "~/.local/bin/desktop-theme-switcher-editor"
            Layout.fillWidth: true
        }

        QQC2.Label {
            text: i18n("Leave empty for auto-detection. Can point to run.sh, main.py or a command in PATH.")
            wrapMode: Text.WordWrap
            opacity: 0.7
            Layout.fillWidth: true
        }
    }
}
