import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Ui

// Something that has to be settled first. Esc and the cross close it; the keyboard stays inside.
// Content goes into a column; `answers` stand below it on the right, the main one last.
T.Popup {
    id: dialog

    required property string title
    property int wide: 576
    default property alias content: body.data
    property alias answers: footer.data

    parent: T.Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(wide, (parent?.width ?? wide) - 2 * Theme.gap4)
    height: Math.min(implicitHeight, (parent?.height ?? 600) - 2 * Theme.gap4)
    implicitHeight: column.implicitHeight + topPadding + bottomPadding
    padding: Theme.gap5
    topPadding: Theme.gap5 + 8
    modal: true
    dim: true
    focus: true
    closePolicy: T.Popup.CloseOnEscape

    contentItem: ColumnLayout {
        id: column

        spacing: Theme.gap4
        Accessible.role: Accessible.Dialog
        Accessible.name: dialog.title

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.gap4

            Heading {
                Layout.fillWidth: true
                Layout.topMargin: Theme.gap1
                Layout.alignment: Qt.AlignTop
                text: dialog.title
                font: Theme.heading
            }

            IconButton {
                Layout.alignment: Qt.AlignTop
                Layout.rightMargin: -Theme.gap2
                Layout.topMargin: -Theme.gap1
                label: "Close"
                symbol: "x"
                onClicked: dialog.close()
            }
        }

        Scroll {
            id: scroll

            Layout.fillWidth: true
            Layout.fillHeight: true
            // Focus rings and the scroll bar need a little room at the edges.
            Layout.leftMargin: -Theme.gap2
            Layout.rightMargin: -Theme.gap2
            implicitHeight: body.implicitHeight + 2 * Theme.gap1

            ColumnLayout {
                id: body

                x: Theme.gap2
                y: Theme.gap1
                width: scroll.width - 2 * Theme.gap2
                spacing: Theme.gap4
            }
        }

        RowLayout {
            id: footer

            Layout.alignment: Qt.AlignRight
            Layout.topMargin: Theme.gap2
            visible: visibleChildren.length > 0
            spacing: Theme.gap2
        }
    }

    background: Rectangle {
        color: Theme.page

        Rectangle {
            width: parent.width
            height: 8
            color: Theme.cloth
        }
    }

    T.Overlay.modal: Rectangle {
        color: Theme.shade
    }

    enter: Transition {
        NumberAnimation {
            property: "opacity"
            from: 0
            to: 1
            duration: Theme.quick
        }
    }
}
