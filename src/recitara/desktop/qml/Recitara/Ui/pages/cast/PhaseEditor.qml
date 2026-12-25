pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// One stretch of the book: its name, where it begins, and how the voice gets there.
Disclosure {
    id: part

    required property TimelineBridge timeline

    readonly property var phase: timeline.phase
    readonly property bool movable: phase.opening === false

    label: "Name, place and manner of this change"

    Rectangle {
        Layout.fillWidth: true
        implicitHeight: column.implicitHeight + 2 * Theme.gap4
        color: Theme.well

        ColumnLayout {
            id: column

            x: Theme.gap4
            y: Theme.gap4
            width: parent.width - 2 * Theme.gap4
            spacing: Theme.gap3

            TextField {
                id: field

                Layout.fillWidth: true
                label: "Name of this stretch"
                placeholder: "50 years old"
                hint: "Only for you, to know this stretch again."
                onSettled: text => part.timeline.rename(text)

                FieldValue {
                    into: field
                    value: part.phase.label ?? ""
                }
            }

            Select {
                Layout.fillWidth: true
                visible: part.movable
                label: "Begins in"
                options: part.timeline.chapters
                value: part.phase.chapter
                onPicked: value => part.timeline.beginInChapter(value)
            }

            Select {
                Layout.fillWidth: true
                visible: part.movable
                label: "At the paragraph"
                hint: "From here on the voice sounds like this."
                options: part.timeline.paragraphs
                value: part.phase.paragraph
                onPicked: value => part.timeline.beginAtParagraph(value)
            }

            Choice {
                Layout.fillWidth: true
                visible: part.movable
                label: "The voice changes"
                hint: "Suddenly suits a cold or an injury, gradually somebody who grows older."
                options: [
                    {
                        value: false,
                        text: "Suddenly, here"
                    },
                    {
                        value: true,
                        text: "Gradually, until here",
                        disabled: !part.timeline.canGlide
                    }
                ]
                value: part.phase.glide
                onPicked: value => part.timeline.setGlide(value)
            }

            Words {
                Layout.fillWidth: true
                visible: part.movable && text !== ""
                text: part.timeline.glideNote
                font: Theme.small
                color: Theme.wait
            }

            Button {
                Layout.leftMargin: -10
                size: "small"
                look: "quiet"
                symbol: "trash"
                text: "Remove this change"
                onClicked: part.timeline.remove()
            }
        }
    }
}
