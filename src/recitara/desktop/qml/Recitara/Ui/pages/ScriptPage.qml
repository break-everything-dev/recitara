pragma ComponentBehavior: Bound
import QtQuick
import Recitara.Bridge
import Recitara.Ui

// The Script page: the prompt book, one chapter at a time, or how to get one.
FocusScope {
    id: page

    required property ScriptBridge bridge
    required property Navigation navigation
    required property Loudspeaker loudspeaker

    Empty {
        x: Theme.gap6
        y: Theme.gap6
        width: parent.width - 2 * Theme.gap6
        visible: page.bridge.blank
        title: "The script is still blank"
        text: "After the first reading you see here who says what, how they say it, and what can be heard around them."

        Button {
            look: "solid"
            text: "Go to the first reading"
            onClicked: page.navigation.openSection("text")
        }
    }

    ScriptToolbar {
        id: toolbar

        width: parent.width
        // The sheet goes away below it.
        z: 1
        visible: !page.bridge.blank
        bridge: page.bridge
        onStepped: sheet.take()
    }

    Loading {
        x: sheet.side
        y: toolbar.height + Theme.gap5
        visible: !page.bridge.blank && !page.bridge.set && page.bridge.missing === ""
        what: "the script"
    }

    Problem {
        x: sheet.side
        y: toolbar.height
        width: Math.min(640, parent.width - 2 * sheet.side)
        visible: page.bridge.missing !== ""
        title: "Could not fetch the script"
        text: page.bridge.missing
        action: "Try again"
        onActed: page.bridge.reload()
    }

    ScriptSheet {
        id: sheet

        anchors.top: toolbar.bottom
        width: parent.width
        anchors.bottom: parent.bottom
        visible: page.bridge.set
        focus: true
        bridge: page.bridge
        navigation: page.navigation
        loudspeaker: page.loudspeaker
    }

    NewCharacterDialog {
        bridge: page.bridge.newcomer
    }
}
