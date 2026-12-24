import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Ui

// One of several things to include. For something that takes effect at once, use a Switch.
T.CheckBox {
    id: control

    // Its name for screen readers, where the words that say it stand elsewhere.
    property string label: text
    property string hint: ""
    property bool on: false
    // Cannot be changed now, but still says something that counts: only the box fades.
    property bool fixed: false

    // The user wants it so; the page decides what `on` becomes.
    signal chosen(bool on)

    implicitWidth: text === "" ? 20 : implicitContentWidth
    implicitHeight: Math.max(24, implicitContentHeight)
    checked: on
    hoverEnabled: true
    enabled: !fixed
    opacity: enabled || fixed ? 1 : 0.5
    font: Theme.body
    Accessible.name: label
    Accessible.description: hint
    onToggled: {
        const wanted = checked;
        checked = Qt.binding(() => on);
        chosen(wanted);
    }

    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }

    indicator: Rectangle {
        y: 2
        width: 20
        height: 20
        radius: 4
        opacity: control.fixed ? 0.5 : 1
        color: control.checked ? Theme.solid : Theme.page
        border.width: Theme.line
        border.color: control.checked ? Theme.solid : control.hovered ? Theme.ink : Theme.edge

        Icon {
            anchors.centerIn: parent
            visible: control.checked
            name: "check"
            size: 14
            thickness: 3
            color: Theme.solidWords
        }

        FocusRing {
            shown: control.visualFocus
            corner: 4
        }
    }

    contentItem: ColumnLayout {
        spacing: 2
        visible: control.text !== ""

        Words {
            Layout.fillWidth: true
            Layout.leftMargin: 20 + Theme.gap2
            Layout.minimumHeight: 24
            verticalAlignment: Text.AlignVCenter
            text: control.text
            font: control.font
            Accessible.ignored: true
        }

        FieldHelp {
            Layout.leftMargin: 20 + Theme.gap2
            hint: control.hint
        }
    }
}
