import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// How loud a sound is under the voices, here or as everywhere.
ColumnLayout {
    id: field

    required property ScriptSounds sounds
    // `level`, `own`, `silent`, `most`, `step` and `levelWords` of ScriptSounds.
    required property var amount

    // Below 0 stands for: as loud as in the whole book.
    signal chosen(real level)

    spacing: Theme.gap1

    Slider {
        id: slider

        Layout.fillWidth: true
        label: "How loud"
        hint: "Compared with the voices."
        words: Math.abs(moving - value) < 0.001 ? (field.amount.levelWords ?? "") : field.sounds.levelWords(moving)
        to: field.amount.most ?? 1
        step: field.amount.step ?? 0.05
        value: field.amount.level ?? 0
        onSettled: value => {
            if (Math.abs(value - field.amount.level) > 0.001)
                field.chosen(value);
        }
    }

    Flow {
        Layout.fillWidth: true
        Layout.leftMargin: -10

        Button {
            visible: field.amount.silent === false
            size: "small"
            look: "quiet"
            text: "Silence it"
            onClicked: field.chosen(0)
        }

        Button {
            visible: field.amount.own === true
            size: "small"
            look: "quiet"
            text: "As loud as in the whole book"
            onClicked: field.chosen(-1)
        }
    }
}
