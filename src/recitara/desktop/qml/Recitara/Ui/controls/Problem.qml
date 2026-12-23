import QtQuick
import QtQuick.Layouts
import Recitara.Ui

// Something went wrong: what happened, and what to do next. With `waits` it is not a fault but
// something that needs the user.
Rectangle {
    id: problem

    property string title: ""
    property string text: ""
    property bool waits: false
    // Words on a button, e.g. "Try again"; without them there is none.
    property string action: ""
    property bool busy: false

    signal acted

    readonly property color signalColour: waits ? Theme.wait : Theme.stop

    implicitWidth: Math.min(640, row.implicitWidth + 2 * Theme.gap4 + 4)
    implicitHeight: row.implicitHeight + 2 * Theme.gap4
    color: waits ? Theme.waitTint : Theme.stopTint
    Accessible.role: Accessible.AlertMessage
    Accessible.name: title + (text !== "" ? ". " + text : "")

    Rectangle {
        width: 4
        height: parent.height
        color: problem.signalColour
    }

    RowLayout {
        id: row

        anchors.fill: parent
        anchors.margins: Theme.gap4
        anchors.leftMargin: Theme.gap4 + 4
        spacing: Theme.gap3

        Icon {
            Layout.alignment: Qt.AlignTop
            name: "triangle-exclamation-point"
            size: 20
            color: problem.signalColour
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.gap2

            Words {
                Layout.fillWidth: true
                visible: text !== ""
                text: problem.title
                font: Theme.strong
            }

            Paragraph {
                Layout.fillWidth: true
                visible: text !== ""
                text: problem.text
            }

            Button {
                visible: text !== ""
                size: "small"
                text: problem.action
                busy: problem.busy
                onClicked: problem.acted()
            }
        }
    }
}
