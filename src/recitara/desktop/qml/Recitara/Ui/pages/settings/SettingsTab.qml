import QtQuick
import Recitara.Ui

// One group in the list of the settings.
ListRow {
    id: tab

    property string symbol: ""

    ruled: false
    implicitHeight: Theme.control
    verticalPadding: 0

    // It lies on the desk and not on paper, so it takes the colour of the page it belongs to.
    background: Rectangle {
        color: tab.current ? Theme.page : tab.hovered || tab.down ? Theme.veil : "transparent"

        Rectangle {
            visible: tab.current
            width: 4
            height: parent.height
            color: Theme.solid
        }
    }

    Row {
        height: Theme.control
        spacing: Theme.gap3

        Icon {
            anchors.verticalCenter: parent.verticalCenter
            name: tab.symbol
        }

        Words {
            anchors.verticalCenter: parent.verticalCenter
            text: tab.label
            font: tab.current ? Theme.strong : Theme.body
            wrapMode: Text.NoWrap
            Accessible.ignored: true
        }
    }
}
