pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// Where a recording is, and a way to go elsewhere in it: with the mouse once it is let go, with
// the arrow keys five seconds at a time. `flags` are moments that deserve a listen.
T.Slider {
    id: control

    required property string label
    // Seconds.
    property real at: 0
    property real duration: 1
    property var flags: []
    // Says a moment in words, such as "0:19 of 9:50".
    property var clock: moment => ""

    signal sought(real moment)

    implicitWidth: 200
    implicitHeight: 28
    from: 0
    to: Math.max(1, duration)
    stepSize: 5
    value: at
    hoverEnabled: true
    wheelEnabled: false
    opacity: enabled ? 1 : 0.45
    Accessible.name: label
    Accessible.description: clock(value)
    onPressedChanged: {
        if (pressed)
            return;
        const wanted = value;
        value = Qt.binding(() => at);
        sought(wanted);
    }

    HoverHandler {
        id: hover

        cursorShape: Qt.PointingHandCursor
    }

    background: Rectangle {
        y: (control.height - height) / 2
        width: control.width
        height: 6
        radius: 3
        color: Theme.faint

        Rectangle {
            width: control.visualPosition * parent.width
            height: parent.height
            radius: 3
            color: Theme.go
        }

        Repeater {
            model: control.flags

            Drawing {
                required property real modelData

                x: modelData / control.to * control.width - 6
                y: -12
                width: 12
                height: 9
                path: "M0 0H12L6 9Z"
                fill: Theme.wait
            }
        }
    }

    handle: Rectangle {
        x: control.visualPosition * (control.width - width)
        y: (control.height - height) / 2
        width: 8
        height: 22
        radius: 3
        color: Theme.ink

        FocusRing {
            shown: control.visualFocus
            corner: 3
        }
    }

    // The moment below the mouse, or below the finger.
    Tip {
        readonly property real there: control.pressed ? control.visualPosition : hover.point.position.x / control.width

        parent: control
        x: Math.max(0, Math.min(there * control.width - implicitWidth / 2, control.width - implicitWidth))
        y: -implicitHeight - Theme.gap2
        delay: 0
        timeout: -1
        visible: hover.hovered || control.pressed
        text: control.clock(Math.max(0, Math.min(1, there)) * control.to)
    }
}
