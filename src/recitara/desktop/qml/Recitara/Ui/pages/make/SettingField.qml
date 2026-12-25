pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// One setting of the book: its control, a line of help, and the way back to the usual value once
// it has another one.
ColumnLayout {
    id: field

    required property BookSettingsBridge bridge
    // One row of a group; see model/book_settings.py.
    required property string name
    required property string label
    required property string about
    required property string control
    required property var value
    required property string words
    required property real least
    required property real most
    required property real step
    required property var options
    required property string back
    required property string error

    spacing: Theme.gap1

    Loader {
        Layout.fillWidth: true
        sourceComponent: ({
                switch: onOrOff,
                amount: amount,
                language: language,
                number: number,
                name: named
            })[field.control]
    }

    Link {
        visible: field.back !== ""
        text: field.back
        font: Theme.small
        Accessible.name: field.label + ": " + field.back
        onClicked: field.bridge.reset(field.name)
    }

    Component {
        id: onOrOff

        Switch {
            label: field.label
            hint: field.about
            on: field.value === true
            onToggled: on => field.bridge.choose(field.name, on)
        }
    }

    Component {
        id: amount

        Slider {
            label: field.label
            hint: field.about
            words: field.bridge.inWords(field.name, moving)
            from: field.least
            to: field.most
            step: field.step
            value: field.value
            onSettled: value => field.bridge.choose(field.name, value)
        }
    }

    Component {
        id: language

        Select {
            label: field.label
            hint: field.about
            options: field.options
            value: field.value
            onPicked: value => field.bridge.choose(field.name, value)
        }
    }

    Component {
        id: number

        ColumnLayout {
            spacing: Theme.gap2

            TextField {
                id: digits

                Layout.fillWidth: true
                label: field.label
                hint: field.about
                error: field.error
                editor.inputMethodHints: Qt.ImhDigitsOnly
                onSettled: text => field.bridge.enter(field.name, text)

                FieldValue {
                    into: digits
                    value: String(field.value)
                }
            }

            Button {
                size: "small"
                symbol: "refresh-cw"
                text: "Take another number"
                onClicked: field.bridge.draw(field.name)
            }
        }
    }

    Component {
        id: named

        SuggestField {
            id: typed

            label: field.label
            hint: field.about
            error: field.error
            placeholder: "auto, chosen for you"
            suggestions: field.options
            editor.inputMethodHints: Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
            onSettled: text => field.bridge.enter(field.name, text)
            onSuggested: text => field.bridge.enter(field.name, text)

            FieldValue {
                into: typed
                value: field.value
            }
        }
    }
}
