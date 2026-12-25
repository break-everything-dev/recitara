import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The few decisions before the recording: who reads, how, and what is heard behind them.
ColumnLayout {
    id: choices

    required property ChoicesBridge bridge
    readonly property var values: bridge.values

    spacing: Theme.gap5

    Heading {
        Layout.fillWidth: true
        text: "Who reads"
    }

    Choice {
        Layout.fillWidth: true
        Layout.topMargin: -Theme.gap3
        label: "Who reads"
        labelHidden: true
        stacked: true
        options: choices.bridge.readers
        value: choices.values.cast_mode
        onPicked: value => choices.bridge.choose("cast_mode", value)
    }

    Heading {
        Layout.fillWidth: true
        text: "How they read"
    }

    Choice {
        Layout.fillWidth: true
        Layout.topMargin: -Theme.gap3
        label: "How they read"
        labelHidden: true
        stacked: true
        options: choices.bridge.styles
        value: choices.values.reading_style
        onPicked: value => choices.bridge.choose("reading_style", value)
    }

    Heading {
        Layout.fillWidth: true
        Layout.topMargin: Theme.gap5
        text: "Background sounds"
    }

    Switch {
        Layout.fillWidth: true
        label: "Let the scenes be heard"
        hint: "Wind in the trees, a crackling fire, the clank of a chain. Always under the voices."
        on: choices.values.soundscape.enabled
        onToggled: on => choices.bridge.choose("soundscape.enabled", on)
    }

    ColumnLayout {
        Layout.fillWidth: true
        visible: choices.values.soundscape.enabled
        spacing: Theme.gap5

        SoundDiagram {
            Layout.fillWidth: true
            bed: scene.moving
            cue: mention.moving
        }

        GridLayout {
            Layout.fillWidth: true
            columns: width < 460 ? 1 : 2
            columnSpacing: Theme.gap6
            rowSpacing: Theme.gap4

            Slider {
                id: scene

                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Layout.alignment: Qt.AlignTop
                label: "During a scene"
                hint: choices.bridge.about("soundscape.bed_level")
                words: choices.bridge.percent(moving)
                from: 0
                to: 0.3
                step: 0.01
                value: choices.values.soundscape.bed_level
                onSettled: value => choices.bridge.choose("soundscape.bed_level", value)
            }

            Slider {
                id: mention

                Layout.fillWidth: true
                Layout.preferredWidth: 1
                Layout.alignment: Qt.AlignTop
                label: "When the text mentions it"
                hint: choices.bridge.about("soundscape.cue_level")
                words: choices.bridge.percent(moving)
                from: 0
                to: 1
                step: 0.05
                value: choices.values.soundscape.cue_level
                onSettled: value => choices.bridge.choose("soundscape.cue_level", value)
            }
        }

        Switch {
            Layout.fillWidth: true
            label: "Let rooms sound like rooms"
            hint: "A church echoes, a bedroom does not."
            on: choices.values.soundscape.room_acoustics
            onToggled: on => choices.bridge.choose("soundscape.room_acoustics", on)
        }
    }
}
