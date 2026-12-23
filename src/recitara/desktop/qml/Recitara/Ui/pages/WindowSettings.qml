import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// What closing the window means, and where Recitara can be found while it is closed.
ColumnLayout {
    id: group

    required property SettingsBridge bridge

    spacing: Theme.gap5

    Choice {
        Layout.fillWidth: true
        label: "When I close the window"
        stacked: true
        optionWidth: 480
        options: group.bridge.closings
        value: group.bridge.closing
        onPicked: value => group.bridge.setClosing(value)
    }

    Switch {
        Layout.fillWidth: true
        label: "Always show the icon in the system tray"
        hint: "Otherwise it is only there while Recitara runs without a window."
        on: group.bridge.alwaysInTray
        onToggled: on => group.bridge.setAlwaysInTray(on)
    }

    Switch {
        Layout.fillWidth: true
        visible: group.bridge.menuPossible
        enabled: group.bridge.busy !== "menu"
        label: "Show Recitara in the menu of programs"
        hint: "Then you can start it without a terminal, and pin it to the panel."
        on: group.bridge.inMenu
        onToggled: on => group.bridge.setInMenu(on)
    }
}
