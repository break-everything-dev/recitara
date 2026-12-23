pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// What most lines do not need: strength, pace, breath and a note to the speaker.
Disclosure {
    id: nuances

    required property ScriptNote writing

    readonly property var line: writing.line

    label: "More ways to say it"

    Slider {
        id: strength

        Layout.fillWidth: true
        label: "Strength of the mood"
        words: nuances.writing.strengthWords(moving)
        step: 0.1
        value: nuances.line.intensity ?? 0.5
        onSettled: value => nuances.writing.direct("intensity", value)
    }

    Slider {
        id: pace

        Layout.fillWidth: true
        label: "Pace"
        words: nuances.writing.paceWords(moving)
        from: 0.6
        to: 1.6
        step: 0.05
        value: nuances.line.pace ?? 1
        onSettled: value => nuances.writing.direct("pace", value)
    }

    Words {
        text: "You can hear that they are"
        font: Theme.strong
    }

    GridLayout {
        Layout.fillWidth: true
        Layout.topMargin: -Theme.gap2
        columns: 2
        columnSpacing: Theme.gap2
        rowSpacing: Theme.gap1

        Repeater {
            model: nuances.line.states ?? []

            CheckBox {
                required property var modelData

                Layout.fillWidth: true
                text: modelData.text
                on: modelData.on
                onChosen: on => nuances.writing.setState(modelData.value, on)
            }
        }
    }

    TextField {
        id: advice

        Layout.fillWidth: true
        label: "Note to the speaker"
        hint: "Some voices can follow it, others ignore it."
        onSettled: text => nuances.writing.direct("note", text.trim())

        FieldValue {
            into: advice
            value: nuances.line.note ?? ""
        }
    }
}
