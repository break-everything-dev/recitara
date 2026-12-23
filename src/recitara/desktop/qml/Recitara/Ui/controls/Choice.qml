pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Ui

// One of a few, all of them in sight. `options` is a list of { value, text } and may have `hint`
// and `disabled`. Arrow keys move the choice, as among radio buttons everywhere.
//
// `stacked` is for options that need a sentence each; otherwise they stand in a row.
ColumnLayout {
    id: field

    required property string label
    property bool labelHidden: false
    property string hint: ""
    property var options: []
    property var value: undefined
    property bool stacked: false
    // Stacked options share the width while each has at least this much.
    property int optionWidth: 240

    signal picked(var value)

    readonly property int chosen: options.findIndex(option => option.value === value)

    function _step(from: int, by: int) {
        for (let i = 1; i <= options.length; ++i) {
            const next = (from + by * i + options.length * i) % options.length;
            if (options[next].disabled !== true) {
                (repeater.itemAt(next) as Item).forceActiveFocus(Qt.TabFocusReason);
                picked(options[next].value);
                return;
            }
        }
    }

    spacing: Theme.gap1
    Accessible.role: Accessible.Grouping
    Accessible.name: label

    FieldLabel {
        Layout.bottomMargin: Theme.gap1
        text: field.labelHidden ? "" : field.label
    }

    GridLayout {
        id: grid

        readonly property int fitting: Math.max(1, Math.floor((width + columnSpacing) / (field.optionWidth + columnSpacing)))

        Layout.fillWidth: true
        columns: field.stacked ? Math.min(fitting, field.options.length) : -1
        columnSpacing: Theme.gap2
        rowSpacing: Theme.gap2
        visible: field.stacked
    }

    Flow {
        id: flow

        Layout.fillWidth: true
        spacing: Theme.gap2
        visible: !field.stacked
    }

    Repeater {
        id: repeater

        model: field.options

        T.RadioButton {
            id: option

            required property int index
            required property var modelData

            parent: field.stacked ? grid : flow
            Layout.fillWidth: true
            Layout.fillHeight: true
            // Only the chosen one can be reached with Tab; the arrows do the rest.
            focusPolicy: Qt.ClickFocus
            activeFocusOnTab: index === Math.max(0, field.chosen)
            implicitWidth: field.stacked ? field.optionWidth : implicitContentWidth + leftPadding + rightPadding
            implicitHeight: Math.max(Theme.control, implicitContentHeight + topPadding + bottomPadding)
            horizontalPadding: field.stacked ? Theme.gap4 : 14
            verticalPadding: field.stacked ? Theme.gap3 : 6
            enabled: field.enabled && modelData.disabled !== true
            checked: index === field.chosen
            autoExclusive: false
            hoverEnabled: true
            opacity: enabled ? 1 : 0.5
            Accessible.name: modelData.text
            Accessible.description: modelData.hint ?? ""
            onClicked: {
                checked = Qt.binding(() => index === field.chosen);
                if (index !== field.chosen)
                    field.picked(modelData.value);
            }
            Keys.onLeftPressed: field._step(index, -1)
            Keys.onUpPressed: field._step(index, -1)
            Keys.onRightPressed: field._step(index, 1)
            Keys.onDownPressed: field._step(index, 1)

            HoverHandler {
                cursorShape: Qt.PointingHandCursor
            }

            contentItem: ColumnLayout {
                spacing: 2

                Words {
                    Layout.fillWidth: true
                    Layout.alignment: field.stacked ? Qt.AlignTop : Qt.AlignVCenter
                    text: option.modelData.text
                    font: field.stacked ? Theme.strong : Theme.body
                    color: option.checked ? Theme.onSolid : Theme.ink
                    wrapMode: field.stacked ? Text.Wrap : Text.NoWrap
                    Accessible.ignored: true
                }

                Words {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    visible: text !== ""
                    text: option.modelData.hint ?? ""
                    font: Theme.small
                    lineHeight: 1.1
                    color: option.checked ? Theme.onSolid : Theme.soft
                    Accessible.ignored: true
                }
            }

            background: Rectangle {
                radius: Theme.round
                color: option.checked ? Theme.solid : Theme.page
                border.width: Theme.line
                border.color: option.checked ? Theme.solid : option.hovered ? Theme.ink : Theme.edge
            }

            FocusRing {
                shown: option.visualFocus
            }
        }
    }

    FieldHelp {
        hint: field.hint
    }
}
