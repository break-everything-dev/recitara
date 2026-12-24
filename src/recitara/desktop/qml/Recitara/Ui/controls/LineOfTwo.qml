import QtQuick
import QtQuick.Layouts
import Recitara.Ui

// Something to read, and something less important beside it. For the lines of `Lines`.
Item {
    id: line

    property string text: ""
    property string aside: ""
    // On the left, all of them in a column of the same width.
    property bool asideFirst: false
    property bool ruled: !asideFirst

    width: parent?.width ?? 0
    implicitHeight: row.implicitHeight + (ruled ? 2 * Theme.gap2 : 4)
    Accessible.role: Accessible.ListItem
    Accessible.name: line.text + ", " + line.aside

    Rectangle {
        visible: line.ruled
        width: parent.width
        height: 1
        color: Theme.hair
    }

    RowLayout {
        id: row

        anchors.verticalCenter: parent.verticalCenter
        width: parent.width
        spacing: Theme.gap4
        layoutDirection: line.asideFirst ? Qt.RightToLeft : Qt.LeftToRight

        Words {
            Layout.fillWidth: true
            text: line.text
            wrapMode: Text.Wrap
            Accessible.ignored: true
        }

        Words {
            Layout.alignment: Qt.AlignTop
            Layout.preferredWidth: line.asideFirst ? Theme.sized(80) : implicitWidth
            text: line.aside
            color: Theme.soft
            wrapMode: Text.NoWrap
            Accessible.ignored: true
        }
    }
}
