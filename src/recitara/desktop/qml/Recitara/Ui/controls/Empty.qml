import QtQuick
import QtQuick.Layouts
import Recitara.Ui

// A page with nothing on it yet: what belongs here, and how to get it. Buttons go below.
ColumnLayout {
    id: empty

    property string title: ""
    property string text: ""
    default property alias actions: row.data

    spacing: Theme.gap4

    Heading {
        Layout.fillWidth: true
        Layout.maximumWidth: 544
        level: 1
        text: empty.title
    }

    Paragraph {
        Layout.fillWidth: true
        Layout.maximumWidth: 544
        visible: text !== ""
        text: empty.text
        font: Theme.large
        color: Theme.soft
    }

    RowLayout {
        id: row

        Layout.topMargin: Theme.gap2
        spacing: Theme.gap2
    }
}
