pragma ComponentBehavior: Bound
import QtQuick
import Recitara.Ui

// A sentence of phrases, each marked by how we know it: "A girl's voice, about 15, rather high."
// `phrases` is a list of { text, basis }. A line breaks between phrases, never inside of one.
//
// With `linked` a click on a phrase is answered by `picked`. That is a shortcut for the mouse: the
// same has to be within reach of the keyboard somewhere else.
Flow {
    id: flow

    property var phrases: []
    property font font: Theme.body
    // What ends the sentence; empty for a bare list.
    property string end: "."
    // Something to say after the last phrase.
    property string more: ""
    property bool linked: false

    signal picked(var phrase)

    spacing: 0

    Repeater {
        model: flow.phrases

        Marked {
            id: phrase

            required property int index
            required property var modelData

            text: modelData.text
            basis: modelData.basis
            font: flow.font
            // The blank belongs to the phrase, so that a new line starts with a letter.
            after: (index < flow.phrases.length - 1 ? "," : flow.end) + " "
            height: implicitHeight + 2

            Rectangle {
                z: -1
                width: parent.width
                height: parent.height - 2
                visible: pointer.hovered
                color: Theme.veil
            }

            HoverHandler {
                id: pointer

                enabled: flow.linked
                cursorShape: Qt.PointingHandCursor
            }

            TapHandler {
                enabled: flow.linked
                // Takes the click for itself: the row around it means something else.
                gesturePolicy: TapHandler.ReleaseWithinBounds
                onTapped: flow.picked(phrase.modelData)
            }
        }
    }

    Words {
        visible: text !== ""
        text: flow.more
        font: flow.font
        wrapMode: Text.NoWrap
    }
}
