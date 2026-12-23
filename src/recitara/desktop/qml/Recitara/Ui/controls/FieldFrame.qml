import QtQuick
import Recitara.Ui

// The box around something to fill in.
Rectangle {
    property bool focused: false
    property bool wrong: false
    property bool pointed: false

    radius: Theme.round
    color: Theme.page
    border.width: focused ? 3 : Theme.line
    border.color: wrong ? Theme.stop : focused ? Theme.focus : pointed ? Theme.ink : Theme.edge
}
