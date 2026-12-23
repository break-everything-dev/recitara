import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// Underlined words in a sentence that lead somewhere else.
T.Button {
    id: control

    property color color: Theme.ink

    implicitWidth: implicitContentWidth
    implicitHeight: implicitContentHeight
    font: Theme.body
    hoverEnabled: true
    Accessible.role: Accessible.Link
    Accessible.name: text

    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }

    contentItem: Words {
        text: control.text
        font.family: control.font.family
        font.pixelSize: control.font.pixelSize
        font.weight: control.font.weight
        font.underline: true
        color: control.color
        opacity: control.down ? 0.7 : 1
        Accessible.ignored: true
    }

    FocusRing {
        shown: control.visualFocus
        corner: 3
    }
}
