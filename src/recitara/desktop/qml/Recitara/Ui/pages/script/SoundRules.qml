import QtQuick
import QtQuick.Layouts
import Recitara.Ui

// The small print of changing a sound.
ColumnLayout {
    id: rules

    property bool silent: false

    signal makeWanted

    spacing: 2

    Words {
        Layout.fillWidth: true
        text: rules.silent ? "Background sounds are switched off for this book." : "Another reading of the book leaves all sounds of this chapter alone once you have changed one."
        font: Theme.small
        lineHeight: 1.1
        color: Theme.soft
    }

    Link {
        visible: rules.silent
        text: "Switch them on"
        font: Theme.small
        onClicked: rules.makeWanted()
    }
}
