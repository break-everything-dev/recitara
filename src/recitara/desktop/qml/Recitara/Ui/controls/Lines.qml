import QtQuick
import Recitara.Ui

// A short list of things to read, which scrolls by itself once it is higher than `most`.
Scroll {
    id: lines

    required property string label
    property int most: 256
    property alias rows: repeater.model
    property alias delegate: repeater.delegate

    implicitHeight: Math.min(most, column.implicitHeight)
    Accessible.role: Accessible.List
    Accessible.name: label

    Column {
        id: column

        // Room for the scroll bar.
        width: lines.width - Theme.gap3

        Repeater {
            id: repeater
        }
    }
}
