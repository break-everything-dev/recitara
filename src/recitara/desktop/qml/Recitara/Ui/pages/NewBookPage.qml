import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Where books come in: from this computer or from Project Gutenberg.
OpenPage {
    id: page

    required property NewBookBridge bridge

    Heading {
        width: parent.width
        level: 1
        text: "New audiobook"
    }

    Item {
        width: 1
        height: Theme.gap5
    }

    GridLayout {
        width: parent.width
        columns: width < Theme.sized(860) ? 1 : 2
        columnSpacing: Theme.gap6
        rowSpacing: Theme.gap5

        FromFiles {
            Layout.fillWidth: true
            Layout.preferredWidth: 7
            Layout.alignment: Qt.AlignTop
            bridge: page.bridge
            pointedAt: drop.containsDrag
        }

        FromGutenberg {
            Layout.fillWidth: true
            Layout.preferredWidth: 5
            Layout.alignment: Qt.AlignTop
            bridge: page.bridge.catalogue
        }
    }

    // Over the whole page, and not one more line of its content.
    BookDrop {
        id: drop

        parent: page
        veiled: false
        bridge: page.bridge
    }
}
