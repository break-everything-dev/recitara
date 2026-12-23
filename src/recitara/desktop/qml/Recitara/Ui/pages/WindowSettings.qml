import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The part of the settings that is about the window.
Rectangle {
    id: sheet

    required property SettingsBridge bridge

    implicitHeight: column.implicitHeight + 2 * Theme.gap5
    color: Theme.page

    ColumnLayout {
        id: column

        x: Theme.gap5
        y: Theme.gap5
        width: parent.width - 2 * Theme.gap5
        spacing: Theme.gap5

        Heading {
            Layout.fillWidth: true
            text: "The window"
        }

        Choice {
            Layout.fillWidth: true
            label: "Colours"
            options: sheet.bridge.themes
            value: sheet.bridge.theme
            hint: "“System colours” takes them from the desktop, and follows when they change."
            onPicked: value => sheet.bridge.setTheme(value)
        }

        Choice {
            Layout.fillWidth: true
            label: "Motion"
            options: sheet.bridge.motions
            value: sheet.bridge.motion
            onPicked: value => sheet.bridge.setMotion(value)
        }

        Choice {
            Layout.fillWidth: true
            label: "When I close the window"
            stacked: true
            optionWidth: 480
            options: sheet.bridge.closings
            value: sheet.bridge.closing
            onPicked: value => sheet.bridge.setClosing(value)
        }

        Switch {
            Layout.fillWidth: true
            label: "Always show the icon in the system tray"
            hint: "Otherwise it is only there while Recitara runs without a window."
            on: sheet.bridge.alwaysInTray
            onToggled: on => sheet.bridge.setAlwaysInTray(on)
        }
    }
}
