import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Colours, letters and motion.
ColumnLayout {
    id: group

    required property SettingsBridge bridge

    spacing: Theme.gap5

    Choice {
        Layout.fillWidth: true
        label: "Colours"
        options: group.bridge.themes
        value: group.bridge.theme
        hint: "“System colours” takes them from the desktop, and follows when they change."
        onPicked: value => group.bridge.setTheme(value)
    }

    Choice {
        Layout.fillWidth: true
        label: "Size of the text"
        options: group.bridge.textSizes
        value: group.bridge.textSize
        onPicked: value => group.bridge.setTextSize(value)
    }

    Choice {
        Layout.fillWidth: true
        label: "Motion"
        options: group.bridge.motions
        value: group.bridge.motion
        hint: "Reduced: things change without gliding or fading."
        onPicked: value => group.bridge.setMotion(value)
    }
}
