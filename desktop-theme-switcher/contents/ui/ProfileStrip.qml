import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents3

Item {
    id: root

    property var profiles: []
    property int activeIndex: -1
    property bool busy: false
    signal profileSelected(int index, var profile)

    implicitWidth: 520
    implicitHeight: 180

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.smallSpacing
        spacing: Kirigami.Units.smallSpacing

        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing

            PlasmaComponents3.Label {
                text: i18n("Desktop Theme Switcher")
                font.bold: true
                Layout.fillWidth: true
            }

            PlasmaComponents3.Label {
                visible: root.busy
                text: i18n("Applying…")
                opacity: 0.7
            }
        }

        PlasmaComponents3.Label {
            visible: !root.profiles || root.profiles.length === 0
            text: i18n("No profiles loaded. Check your JSON config and click Reload.")
            opacity: 0.7
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
            Layout.fillHeight: true
            verticalAlignment: Text.AlignVCenter
            horizontalAlignment: Text.AlignHCenter
        }

        ListView {
            id: list
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: root.profiles && root.profiles.length > 0
            orientation: ListView.Horizontal
            spacing: Kirigami.Units.smallSpacing
            clip: true
            model: root.profiles
            boundsBehavior: Flickable.StopAtBounds

            // Scroll the horizontal strip with the mouse wheel / touchpad.
            // A horizontal Flickable ignores vertical wheel events by default.
            WheelHandler {
                acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
                onWheel: function(event) {
                    // Touchpads send pixelDelta; mice send angleDelta (120 per notch).
                    var d = event.pixelDelta.y !== 0 ? event.pixelDelta.y : -event.pixelDelta.x;
                    if (d === 0) {
                        var a = event.angleDelta.y !== 0 ? event.angleDelta.y : -event.angleDelta.x;
                        d = a * 0.5;
                    }
                    if (d !== 0) {
                        var maxX = Math.max(0, list.contentWidth - list.width);
                        list.contentX = Math.max(0, Math.min(maxX, list.contentX - d));
                        event.accepted = true;
                    }
                }
            }

            delegate: Item {
                id: card
                width: 160
                height: list.height
                readonly property var profile: modelData
                readonly property bool isActive: index === root.activeIndex
                readonly property string wallpaperPath: profile && profile.wallpaper ? String(profile.wallpaper) : ""
                readonly property string displayName: (profile && profile.name) ? String(profile.name) : (wallpaperPath ? wallpaperPath.split("/").pop() : i18n("Profile %1", index + 1))

                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: card.displayName
                Accessible.description: card.isActive ? i18n("Active profile") : i18n("Apply profile")
                Keys.onPressed: function(event) {
                    if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space) {
                        root.profileSelected(index, card.profile);
                        event.accepted = true;
                    }
                }

                Rectangle {
                    anchors.fill: parent
                    radius: Kirigami.Units.smallSpacing
                    color: Kirigami.Theme.backgroundColor
                    border.width: card.activeFocus ? 3 : (card.isActive ? 2 : 1)
                    border.color: (card.isActive || card.activeFocus) ? Kirigami.Theme.highlightColor : Kirigami.Theme.separatorColor
                    opacity: mouse.containsMouse ? 0.95 : 1.0

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: Kirigami.Units.smallSpacing
                        spacing: Kirigami.Units.smallSpacing

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            radius: 4
                            color: Kirigami.Theme.alternateBackgroundColor
                            clip: true

                            Image {
                                id: thumb
                                anchors.fill: parent
                                asynchronous: true
                                fillMode: Image.PreserveAspectCrop
                                source: card.wallpaperPath ? (card.wallpaperPath.indexOf("file://") === 0 ? card.wallpaperPath : "file://" + card.wallpaperPath) : ""
                                cache: true
                                smooth: true
                                visible: status === Image.Ready
                            }

                            Kirigami.Icon {
                                anchors.centerIn: parent
                                width: Kirigami.Units.iconSizes.large
                                height: Kirigami.Units.iconSizes.large
                                source: "preferences-desktop-wallpaper"
                                visible: thumb.status !== Image.Ready
                                opacity: 0.5
                            }

                            Rectangle {
                                visible: card.isActive
                                anchors.left: parent.left
                                anchors.top: parent.top
                                anchors.margins: 6
                                radius: 4
                                color: Kirigami.Theme.highlightColor
                                width: activeLabel.implicitWidth + 10
                                height: activeLabel.implicitHeight + 4

                                PlasmaComponents3.Label {
                                    id: activeLabel
                                    anchors.centerIn: parent
                                    text: i18n("Active")
                                    color: Kirigami.Theme.highlightedTextColor
                                    font.pointSize: Kirigami.Theme.smallFont.pointSize
                                }
                            }
                        }

                        PlasmaComponents3.Label {
                            Layout.fillWidth: true
                            text: card.displayName
                            elide: Text.ElideRight
                            horizontalAlignment: Text.AlignHCenter
                            font.bold: card.isActive
                        }
                    }

                    MouseArea {
                        id: mouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            card.forceActiveFocus();
                            root.profileSelected(index, card.profile);
                        }
                    }
                }
            }

            QQC2.ScrollBar.horizontal: QQC2.ScrollBar {
                policy: QQC2.ScrollBar.AsNeeded
            }
        }
    }
}
