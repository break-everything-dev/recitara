import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Ui

// An amount. `words` says it for people; `edited` comes while it moves, `settled` once it is let
// go, which is the moment to send it anywhere.
ColumnLayout {
    id: field

    required property string label
    // For a slider that a symbol beside it explains.
    property bool labelHidden: false
    property string words: ""
    property string hint: ""
    property real value: 0
    property real from: 0
    property real to: 1
    property real step: 0.05
    // Names for the two ends.
    property string low: ""
    property string high: ""

    signal edited(real value)
    signal settled(real value)

    // A page that shows changes at once binds `words` to what is under the finger.
    readonly property real moving: control.value

    spacing: 2

    RowLayout {
        Layout.fillWidth: true
        visible: !field.labelHidden
        spacing: Theme.gap3

        FieldLabel {
            text: field.label
        }

        Words {
            text: field.words
            color: Theme.soft
            wrapMode: Text.NoWrap
            font: Theme.numbers
            Accessible.ignored: true
        }
    }

    T.Slider {
        id: control

        Layout.fillWidth: true
        implicitWidth: 160
        implicitHeight: 24
        from: field.from
        to: field.to
        stepSize: field.step
        snapMode: T.Slider.SnapAlways
        value: field.value
        hoverEnabled: true
        wheelEnabled: false
        opacity: enabled ? 1 : 0.45
        Accessible.name: field.label
        Accessible.description: field.words
        onMoved: field.edited(value)
        onPressedChanged: {
            if (pressed)
                return;
            // Arrow keys press and release the handle, too.
            const reached = value;
            value = Qt.binding(() => field.value);
            field.settled(reached);
        }

        background: Rectangle {
            x: control.leftPadding
            y: control.topPadding + (control.availableHeight - height) / 2
            width: control.availableWidth
            height: 4
            radius: 2
            color: Theme.edge

            Rectangle {
                width: control.handle.x + control.handle.width / 2
                height: parent.height
                radius: 2
                color: Theme.solid
            }
        }

        handle: Rectangle {
            x: control.leftPadding + control.visualPosition * (control.availableWidth - width)
            y: control.topPadding + (control.availableHeight - height) / 2
            width: 14
            height: 22
            radius: 4
            color: Theme.solid
            border.width: 2
            border.color: Theme.page

            FocusRing {
                shown: control.visualFocus
                corner: 4
                distance: 0
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        visible: field.low !== "" || field.high !== ""

        Words {
            Layout.fillWidth: true
            text: field.low
            font: Theme.small
            color: Theme.soft
        }

        Words {
            text: field.high
            font: Theme.small
            color: Theme.soft
        }
    }

    FieldHelp {
        hint: field.hint
    }
}
