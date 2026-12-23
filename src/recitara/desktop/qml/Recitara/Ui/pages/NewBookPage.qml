import QtQuick
import Recitara.Bridge
import Recitara.Ui

// Where books come in. To be built.
OpenPage {
    id: page

    required property NewBookBridge bridge

    widest: 760

    Heading {
        width: parent.width
        level: 1
        text: "New audiobook"
    }
}
