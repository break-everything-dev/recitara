import QtQuick
import Recitara.Ui

// A word or two about something, such as "Tested". `strong` is for the one that recommends.
Rectangle {
    id: badge

    property string text: ""
    property bool strong: false

    implicitWidth: words.implicitWidth + 2 * 9
    implicitHeight: words.implicitHeight + 4
    radius: height / 2
    color: strong ? Theme.solid : "transparent"
    border.width: strong ? 0 : Theme.line
    border.color: Theme.edge

    Words {
        id: words

        anchors.centerIn: parent
        text: badge.text
        font: Theme.small
        color: badge.strong ? Theme.solidWords : Theme.soft
        wrapMode: Text.NoWrap
    }
}
