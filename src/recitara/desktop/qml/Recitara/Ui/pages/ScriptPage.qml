import QtQuick
import Recitara.Bridge
import Recitara.Ui

// The Script page of an open book. To be built.
FocusScope {
    id: page

    required property ScriptBridge bridge
    required property Navigation navigation

    Heading {
        x: Theme.gap6
        y: Theme.gap6
        level: 1
        text: "Script"
    }
}
