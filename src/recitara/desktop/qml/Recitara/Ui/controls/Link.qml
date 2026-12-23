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
        id: words

        text: control.text
        font.family: control.font.family
        font.pixelSize: control.font.pixelSize
        font.weight: control.font.weight
        // The font's own line runs through the feet of the letters; ours keeps clear of most.
        // Set and not bound: the number of lines depends on the font, for all Qt knows.
        onLineCountChanged: font.underline = lineCount > 1
        color: control.color
        opacity: control.down ? 0.7 : 1
        Accessible.ignored: true

        Rectangle {
            visible: words.lineCount === 1
            y: Math.round(words.baselineOffset + words.font.pixelSize * 0.2)
            width: Math.min(words.implicitWidth, words.width)
            height: control.hovered ? 2 : 1
            color: words.color
        }
    }

    FocusRing {
        shown: control.visualFocus
        corner: 3
    }
}
