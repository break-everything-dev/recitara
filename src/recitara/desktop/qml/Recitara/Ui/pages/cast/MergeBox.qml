import QtQuick
import QtQuick.Layouts
import Recitara.Ui

// For "Mr. Otis" and "the Minister", when the reading took them for two people.
ColumnLayout {
    id: part

    required property string name
    required property var others
    property bool busy: false

    property string keep: ""
    readonly property string keeper: Array.from(others).find(one => one.value === keep)?.text ?? ""

    signal merged(string keep)

    // A choice made for one person must not be waiting for the next.
    onNameChanged: keep = ""

    spacing: Theme.gap2

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.gap2

        Select {
            id: select

            Layout.fillWidth: true
            label: "The same person as"
            options: part.others
            value: part.keep
            onPicked: value => part.keep = value
        }

        Button {
            Layout.alignment: Qt.AlignBottom
            text: "Merge"
            enabled: part.keep !== "" && !part.busy
            busy: part.busy
            onClicked: part.merged(part.keep)
        }
    }

    Words {
        Layout.fillWidth: true
        visible: part.keep === ""
        text: "If the reading took one person for two, such as “Mr. Otis” and “the Minister”."
        font: Theme.small
        color: Theme.soft
    }

    Words {
        Layout.fillWidth: true
        visible: part.keep !== ""
        text: "All lines of " + part.name + " go to " + part.keeper + ", who keeps their voice. This cannot be undone."
        font: Theme.small
        color: Theme.soft
    }
}
