pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The control that fits an attribute. Whatever it sets becomes the user's choice.
Loader {
    id: control

    required property string attribute
    required property var value
    required property VoiceBridge voice

    sourceComponent: ({
            gender: gender,
            timbre: timbre,
            accent: accent
        })[attribute] ?? amount

    Component {
        id: gender

        Choice {
            label: "Change it to"
            options: control.voice.genders
            value: control.value
            onPicked: value => control.voice.setAttribute("gender", value)
        }
    }

    Component {
        id: accent

        Select {
            label: "Change it to"
            options: control.voice.accentsFor(control.value)
            value: control.value
            onPicked: value => control.voice.setAttribute("accent", value)
        }
    }

    Component {
        id: timbre

        ColumnLayout {
            spacing: Theme.gap2

            FieldLabel {
                text: "Choose up to three"
            }

            Flow {
                Layout.fillWidth: true
                spacing: 6

                Repeater {
                    model: control.voice.timbres

                    Chip {
                        required property string modelData

                        text: modelData
                        on: control.value.includes(modelData)
                        enabled: on || control.value.length < control.voice.mostTimbres
                        onClicked: control.voice.toggleTimbre(modelData)
                    }
                }
            }
        }
    }

    Component {
        id: amount

        AmountSlider {
            attribute: control.attribute
            amount: control.value
            voice: control.voice
        }
    }
}
