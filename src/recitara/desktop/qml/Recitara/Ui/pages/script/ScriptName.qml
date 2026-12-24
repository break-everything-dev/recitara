pragma ComponentBehavior: Bound
import QtQuick
import Recitara.Ui

// In the left margin: who speaks, and how, next to the line where it begins. Every line says so
// itself to a screen reader, so for the ear this would be the same again.
//
// A page may have hundreds of them, and they come and go while it scrolls: they are made of as
// little as possible.
MouseArea {
    id: note

    required property string line
    required property real at
    required property string name
    required property string how
    required property bool unsure
    required property int hue

    readonly property int step: Theme.sized(18)

    y: at
    height: manner.y + (how === "" ? 0 : manner.implicitHeight)
    cursorShape: Qt.PointingHandCursor
    Accessible.ignored: true

    Text {
        id: called

        y: 5
        width: parent.width - (note.unsure ? note.step + 3 : 0)
        visible: note.name !== ""
        text: note.name
        font.family: Theme.uiFamily
        font.pixelSize: Theme.textS
        font.weight: Font.Bold
        color: Theme.voiceInk(note.hue)
        lineHeight: note.step
        lineHeightMode: Text.FixedHeight
        horizontalAlignment: Text.AlignRight
        textFormat: Text.PlainText
        wrapMode: Text.WrapAtWordBoundaryOrAnywhere
        Accessible.ignored: true
    }

    Text {
        id: manner

        y: note.name === "" ? 5 : called.y + called.implicitHeight
        width: parent.width
        visible: note.how !== ""
        text: note.how
        font: Theme.small
        color: Theme.soft
        lineHeight: note.step
        lineHeightMode: Text.FixedHeight
        horizontalAlignment: Text.AlignRight
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
        Accessible.ignored: true
    }

    Loader {
        anchors.right: parent.right
        y: called.y + called.implicitHeight - height
        active: note.unsure
        sourceComponent: Rectangle {
            implicitWidth: note.step - 2
            implicitHeight: note.step
            color: Theme.waitTint

            Text {
                anchors.centerIn: parent
                text: "?"
                font: Theme.smallStrong
                color: Theme.wait
                Accessible.ignored: true
            }
        }
    }
}
