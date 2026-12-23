import QtQuick
import Recitara.Bridge
import Recitara.Ui

// Everything that can be set. It takes effect at once.
OpenPage {
    id: page

    required property SettingsBridge bridge

    widest: 760

    Heading {
        width: parent.width
        level: 1
        text: "Settings"
    }

    Item {
        width: 1
        height: Theme.gap5
    }

    WindowSettings {
        width: parent.width
        bridge: page.bridge
    }
}
