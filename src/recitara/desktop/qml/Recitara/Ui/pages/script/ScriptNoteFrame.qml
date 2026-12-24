import QtQuick
import QtQuick.Layouts
import Recitara.Ui

// A note that is being written: beside its place in the text, or across the lower part of the
// window where there is no room beside it (`docked`).
Rectangle {
    id: frame

    required property string label
    property bool docked: false
    default property alias content: body.data
    // Takes the place of the label.
    property alias head: head.data

    signal closed

    implicitHeight: body.y + body.implicitHeight + Theme.gap4 + (docked ? Theme.gap2 : 0)
    color: Theme.page
    border.width: docked ? 0 : 2
    border.color: Theme.ink
    Accessible.role: Accessible.Grouping
    Accessible.name: label
    Keys.onEscapePressed: closed()

    // Nothing behind the note is pressed through it.
    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.AllButtons
    }

    RowLayout {
        id: header

        x: body.x
        y: Theme.gap4
        width: body.width
        spacing: Theme.gap2

        Item {
            id: head

            Layout.fillWidth: true
            implicitHeight: Math.max(childrenRect.height, title.visible ? title.implicitHeight : 0)

            Heading {
                id: title

                width: parent.width
                visible: head.children.length === 1
                text: frame.label
            }
        }

        IconButton {
            Layout.alignment: Qt.AlignTop
            Layout.rightMargin: -Theme.gap2
            label: "Close"
            symbol: "x"
            onClicked: frame.closed()
        }
    }

    ColumnLayout {
        id: body

        x: frame.docked ? Math.max(Theme.gap5, Math.round((frame.width - 640) / 2)) : Theme.gap4
        y: header.y + header.height + Theme.gap3
        width: frame.width - 2 * x
        spacing: Theme.gap4
    }
}
