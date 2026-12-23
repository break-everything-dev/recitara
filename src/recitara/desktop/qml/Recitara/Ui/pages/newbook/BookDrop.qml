import QtQuick
import Recitara.Bridge
import Recitara.Ui

// Lets books be dropped on whatever it covers, and says so while one is held over it.
DropArea {
    id: area

    required property NewBookBridge bridge
    // Whether to cover the page with an invitation; the page for new books has a place of its own.
    property bool veiled: true

    anchors.fill: parent
    onEntered: drag => {
        if (drag.hasUrls)
            drag.accept(Qt.CopyAction);
        else
            drag.accepted = false;
    }
    // A file manager that is told "moved" may take the file away from where it was.
    onPositionChanged: drag => drag.accept(Qt.CopyAction)
    onDropped: drop => {
        drop.accept(Qt.CopyAction);
        area.bridge.take(drop.urls);
    }

    Rectangle {
        anchors.fill: parent
        visible: area.veiled && area.containsDrag
        color: Qt.alpha(Theme.desk, 0.92)

        DashedFrame {
            anchors.fill: parent
            anchors.margins: Theme.gap5
            color: Theme.go
        }

        Column {
            anchors.centerIn: parent
            spacing: Theme.gap3

            Icon {
                anchors.horizontalCenter: parent.horizontalCenter
                name: "book-plus"
                size: 40
                thickness: 1.5
            }

            Heading {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "Drop it to make an audiobook"
                font: Theme.heading
            }
        }
    }
}
