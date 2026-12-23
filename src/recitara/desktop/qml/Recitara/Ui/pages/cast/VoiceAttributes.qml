pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The voice, attribute by attribute. Opening one shows why it is so and lets you change it.
ColumnLayout {
    id: part

    required property VoiceBridge voice

    signal placeOpened(int chapter, int start)
    // An attribute was opened from elsewhere and should be in view.
    signal revealed(Item item)

    spacing: 0

    Heading {
        Layout.fillWidth: true
        Layout.bottomMargin: Theme.gap2
        text: "How the voice sounds"
        font: Theme.title(Theme.sized(17))
    }

    Repeater {
        model: part.voice.attributes

        AttributeRow {
            Layout.fillWidth: true
            voice: part.voice
            onPlaceOpened: (chapter, start) => part.placeOpened(chapter, start)
            onRevealed: item => part.revealed(item)
        }
    }

    Rectangle {
        Layout.fillWidth: true
        implicitHeight: 1
        color: Theme.hair
    }

    Disclosure {
        Layout.fillWidth: true
        Layout.topMargin: Theme.gap3
        label: "The voice in words"

        TextArea {
            id: words

            Layout.fillWidth: true
            label: "What a casting director would write"
            hint: "Engines that make a voice from a description, such as Qwen3-TTS, go by these words as well. Change them if they no longer fit."
            maximumLines: 6
            onSettled: text => part.voice.describe(text)

            FieldValue {
                into: words
                value: part.voice.description
            }
        }
    }
}
