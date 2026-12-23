pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Ui

// One of many. `options` is a list of { value, text } and may have `hint` and `disabled`.
// Typing finds an option; the wheel scrolls the page and never changes the choice.
FocusScope {
    id: field

    required property string label
    property bool labelHidden: false
    property string hint: ""
    property string error: ""
    property var options: []
    property var value: undefined
    // Shown while `value` is none of the options.
    property string placeholder: ""
    property bool small: false
    property alias box: box

    // The user chose something. The page decides what `value` becomes.
    signal picked(var value)

    readonly property int index: options.findIndex(option => option.value === value)

    implicitWidth: column.implicitWidth
    implicitHeight: column.implicitHeight

    ColumnLayout {
        id: column

        width: parent.width
        spacing: Theme.gap1

        FieldLabel {
            text: field.labelHidden ? "" : field.label
        }

        T.ComboBox {
            id: box

            Layout.fillWidth: true
            implicitWidth: 160
            implicitHeight: field.small ? Theme.controlSmall : Theme.control
            focus: true
            model: field.options
            textRole: "text"
            valueRole: "value"
            currentIndex: field.index
            displayText: field.options[field.index]?.text ?? field.placeholder
            leftPadding: Theme.gap3
            rightPadding: Theme.gap3 + Theme.icon + Theme.gap1
            hoverEnabled: true
            wheelEnabled: false
            opacity: enabled ? 1 : 0.5
            font: field.small ? Theme.small : Theme.body
            Accessible.name: field.label
            Accessible.description: field.error !== "" ? field.error : field.hint
            onActivated: index => {
                const option = field.options[index];
                // Back to what the page says, which may be something else in a moment.
                currentIndex = Qt.binding(() => field.index);
                if (option.disabled !== true && option.value !== field.value)
                    field.picked(option.value);
            }

            contentItem: Words {
                text: box.displayText
                font: box.font
                color: field.index < 0 ? Theme.soft : Theme.ink
                verticalAlignment: Text.AlignVCenter
                wrapMode: Text.NoWrap
                elide: Text.ElideRight
                Accessible.ignored: true
            }

            indicator: Icon {
                x: box.width - width - Theme.gap3 + 2
                y: (box.height - height) / 2
                name: "chevron-down"
                color: Theme.soft
            }

            background: FieldFrame {
                focused: box.visualFocus || box.popup.visible
                wrong: field.error !== ""
                pointed: box.hovered
            }

            delegate: T.ItemDelegate {
                id: option

                required property int index
                required property var modelData

                width: ListView.view?.width ?? 0
                implicitHeight: words.implicitHeight + 2 * Theme.gap2
                leftPadding: Theme.gap3
                rightPadding: Theme.gap3
                enabled: modelData.disabled !== true
                highlighted: box.highlightedIndex === index
                hoverEnabled: true
                Accessible.name: modelData.text

                contentItem: RowLayout {
                    id: words

                    spacing: Theme.gap2

                    ColumnLayout {
                        spacing: 1

                        Words {
                            Layout.fillWidth: true
                            text: option.modelData.text
                            font: box.font
                            opacity: option.enabled ? 1 : 0.5
                            Accessible.ignored: true
                        }

                        Words {
                            Layout.fillWidth: true
                            visible: text !== ""
                            text: option.modelData.hint ?? ""
                            font: Theme.small
                            color: Theme.soft
                            Accessible.ignored: true
                        }
                    }

                    Icon {
                        opacity: option.index === field.index ? 1 : 0
                        name: "check"
                        size: 16
                    }
                }

                background: Rectangle {
                    radius: 4
                    color: option.highlighted ? Theme.veil : "transparent"
                }
            }

            popup: T.Popup {
                y: box.height + Theme.gap1
                width: Math.max(box.width, 160)
                height: Math.min(contentItem.implicitHeight + 2 * padding, 380, (parent?.Window.height || 600) - 2 * margins)
                padding: Theme.gap1
                margins: Theme.gap2

                contentItem: ListView {
                    id: list

                    implicitHeight: contentHeight
                    model: box.delegateModel
                    currentIndex: box.highlightedIndex
                    highlightMoveDuration: 0
                    interactive: false
                    clip: true

                    Wheel {
                        view: list
                    }

                    T.ScrollBar.vertical: ScrollBar {}
                }

                background: Rectangle {
                    radius: Theme.round
                    color: Theme.page
                    border.width: 1
                    border.color: Theme.edge
                }
            }
        }

        FieldHelp {
            hint: field.hint
            error: field.error
        }
    }
}
