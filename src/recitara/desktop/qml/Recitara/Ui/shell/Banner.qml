import QtQuick
import QtQuick.Layouts
import Recitara.Ui

// Something about the whole window that will pass: amber, above every page.
Rectangle {
    id: banner

    property string text: ""
    property string action: ""

    signal acted

    visible: text !== ""
    implicitHeight: visible ? row.implicitHeight + 2 * Theme.gap2 : 0
    color: Theme.waitTint
    Accessible.role: Accessible.AlertMessage
    Accessible.name: text

    RowLayout {
        id: row

        anchors.verticalCenter: parent.verticalCenter
        x: Theme.gap5
        width: parent.width - 2 * Theme.gap5
        spacing: Theme.gap3

        Icon {
            name: "unplug"
            size: 20
            color: Theme.wait
        }

        Words {
            Layout.fillWidth: true
            Layout.topMargin: Theme.gap1
            Layout.bottomMargin: Theme.gap1
            text: banner.text
            Accessible.ignored: true
        }

        Button {
            visible: text !== ""
            size: "small"
            text: banner.action
            onClicked: banner.acted()
        }
    }

    Rectangle {
        anchors.bottom: parent.bottom
        width: parent.width
        height: 2
        color: Theme.wait
    }
}
