import QtQuick
import Recitara.Ui

// "Fetching your books…". It waits a moment, so that nothing flashes up when answers are quick.
Words {
    id: line

    // Completes "Fetching …".
    property string what: ""

    text: "Fetching " + what + "…"
    color: Theme.soft
    opacity: 0

    Timer {
        running: line.visible
        interval: 250
        onTriggered: line.opacity = 1
    }

    Behavior on opacity {
        NumberAnimation {
            duration: Theme.quick
        }
    }
}
