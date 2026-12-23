import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// The open part is an index tab: the same material as the desk it leads to.
T.Button {
    id: tab

    property string status: ""
    property bool open: false

    implicitWidth: 180
    implicitHeight: words.implicitHeight + Theme.gap2
    leftPadding: Theme.gap3
    hoverEnabled: true
    Accessible.role: Accessible.PageTab
    Accessible.name: text + ", " + status
    Accessible.selected: open

    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }

    contentItem: Column {
        id: words

        topPadding: Theme.gap2

        Words {
            text: tab.text
            font: Theme.largeStrong
            color: tab.open ? Theme.ink : Theme.clothWords
            wrapMode: Text.NoWrap
            Accessible.ignored: true
        }

        Words {
            width: parent.width - Theme.gap2
            text: tab.status
            font: Theme.small
            color: tab.open ? Theme.soft : Theme.clothSoft
            wrapMode: Text.NoWrap
            elide: Text.ElideRight
            Accessible.ignored: true
        }
    }

    background: Rectangle {
        topLeftRadius: Theme.round
        bottomLeftRadius: Theme.round
        color: tab.open ? Theme.desk : tab.hovered ? Theme.clothHover : "transparent"
    }

    FocusRing {
        shown: tab.visualFocus
        distance: -5
        border.color: tab.open ? Theme.focus : Theme.clothWords
    }
}
