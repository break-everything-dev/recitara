pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Ui

// What the reading found about somebody besides the voice.
ColumnLayout {
    id: part

    // A list of { label, words, basis, reason, quotes }
    required property var traits

    signal placeOpened(int chapter, int start)

    spacing: Theme.gap4

    Rectangle {
        Layout.fillWidth: true
        implicitHeight: 1
        color: Theme.hair
    }

    Heading {
        Layout.fillWidth: true
        text: "What else the reading found"
        font: Theme.title(Theme.sized(17))
    }

    Repeater {
        model: part.traits

        GridLayout {
            id: trait

            required property var modelData

            Layout.fillWidth: true
            columns: width < 340 ? 1 : 2
            columnSpacing: Theme.gap2
            rowSpacing: Theme.gap1

            Words {
                Layout.preferredWidth: Theme.sized(96)
                Layout.alignment: Qt.AlignTop
                text: trait.modelData.label
                color: Theme.soft
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: Theme.gap1

                Words {
                    Layout.fillWidth: true
                    text: trait.modelData.words
                    font: Theme.strong
                }

                Evidence {
                    Layout.fillWidth: true
                    basis: trait.modelData.basis
                    reason: trait.modelData.reason
                    quotes: trait.modelData.quotes
                    linked: true
                    onOpened: quote => part.placeOpened(quote.chapter, quote.start)
                }
            }
        }
    }
}
