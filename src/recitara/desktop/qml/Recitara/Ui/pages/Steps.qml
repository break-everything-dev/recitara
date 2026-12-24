pragma ComponentBehavior: Bound
import QtQuick
import Recitara.Ui

// Four marks: how far a book has come. The words next to it say the same.
Row {
    id: steps

    property int done: 0

    width: 144
    height: 5
    spacing: 3
    Accessible.ignored: true

    Repeater {
        model: 4

        Rectangle {
            required property int index

            width: (steps.width - 3 * steps.spacing) / 4
            height: 5
            color: index < steps.done ? Theme.ink : Theme.faint
        }
    }
}
