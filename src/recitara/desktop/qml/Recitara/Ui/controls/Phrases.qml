pragma ComponentBehavior: Bound
import QtQuick
import Recitara.Ui

// A sentence of phrases, each marked by how we know it: "A girl's voice, about 15, rather high."
// `phrases` is a list of { text, basis }. A line breaks between phrases, never inside of one.
Flow {
    id: flow

    property var phrases: []
    property font font: Theme.body
    // What ends the sentence; empty for a bare list.
    property string end: "."
    // Something to say after the last phrase.
    property string more: ""

    spacing: 0

    Repeater {
        model: flow.phrases

        Marked {
            required property int index
            required property var modelData

            text: modelData.text
            basis: modelData.basis
            font: flow.font
            // The blank belongs to the phrase, so that a new line starts with a letter.
            after: (index < flow.phrases.length - 1 ? "," : flow.end) + " "
            height: implicitHeight + 4
        }
    }

    Words {
        visible: text !== ""
        text: flow.more
        font: flow.font
        wrapMode: Text.NoWrap
    }
}
