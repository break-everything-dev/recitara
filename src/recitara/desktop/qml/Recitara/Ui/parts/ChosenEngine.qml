import QtQuick
import QtQuick.Layouts
import Recitara.Ui

// The one speech engine that is used, and a way to the others.
Rectangle {
    id: chosen

    // { found, name, summary, obstacle }
    required property var engine

    signal othersWanted

    implicitHeight: row.implicitHeight + 2 * Theme.gap4
    color: Theme.well

    GridLayout {
        id: row

        x: Theme.gap4
        y: Theme.gap4
        width: parent.width - 2 * Theme.gap4
        columns: width < 420 ? 1 : 2
        columnSpacing: Theme.gap5
        rowSpacing: Theme.gap3

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.gap1

            Words {
                Layout.fillWidth: true
                text: chosen.engine.name ?? ""
                font: Theme.largeStrong
            }

            Words {
                Layout.fillWidth: true
                text: chosen.engine.summary ?? ""
                color: Theme.soft
            }

            Words {
                Layout.fillWidth: true
                visible: text !== ""
                text: chosen.engine.obstacle ?? ""
                color: Theme.wait
            }
        }

        Button {
            text: chosen.engine.found === true ? "Choose another" : "Show the list"
            onClicked: chosen.othersWanted()
        }
    }
}
