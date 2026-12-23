import QtQuick
import Recitara.Bridge
import Recitara.Ui

// The Listen page of an open book. To be built.
FocusScope {
    id: page

    required property ListenBridge bridge
    required property Navigation navigation
    required property Loudspeaker loudspeaker

    Heading {
        x: Theme.gap6
        y: Theme.gap6
        level: 1
        text: "Listen"
    }
}
