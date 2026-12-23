import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// One of several long entries, such as the speech engines. Where the options are short, use a
// Choice. Whoever holds the group answers `stepped`, which the arrow keys send, by moving on.
T.RadioButton {
    id: control

    property bool on: false
    // Tab leads to one of a group only.
    property bool reachable: on

    signal chosen
    signal stepped(int by)

    implicitWidth: implicitContentWidth + leftPadding + rightPadding
    implicitHeight: Math.max(24, implicitContentHeight)
    leftPadding: 20 + Theme.gap3
    focusPolicy: Qt.ClickFocus
    // Qt insists that whatever has the focus could have been reached.
    activeFocusOnTab: reachable || activeFocus
    autoExclusive: false
    checked: on
    hoverEnabled: true
    opacity: enabled ? 1 : 0.6
    font: Theme.strong
    Accessible.name: text
    onClicked: {
        checked = Qt.binding(() => on);
        if (!on)
            chosen();
    }
    Keys.onUpPressed: stepped(-1)
    Keys.onLeftPressed: stepped(-1)
    Keys.onDownPressed: stepped(1)
    Keys.onRightPressed: stepped(1)

    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }

    indicator: Rectangle {
        y: (control.height - height) / 2
        width: 20
        height: 20
        radius: 10
        color: Theme.page
        border.width: control.checked ? 2 : Theme.line
        border.color: control.checked ? Theme.solid : control.hovered ? Theme.ink : Theme.edge

        Rectangle {
            anchors.centerIn: parent
            visible: control.checked
            width: 10
            height: 10
            radius: 5
            color: Theme.solid
        }

        FocusRing {
            shown: control.visualFocus
            corner: 10
        }
    }

    contentItem: Words {
        text: control.text
        font: control.font
        verticalAlignment: Text.AlignVCenter
        Accessible.ignored: true
    }
}
