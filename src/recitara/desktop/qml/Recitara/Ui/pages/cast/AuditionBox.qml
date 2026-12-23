import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Hear the voice: one of the character's own lines, or any words you like. Ctrl+Enter plays.
Rectangle {
    id: part

    required property AuditionBridge audition
    required property string who

    function take() {
        play.forceActiveFocus(Qt.TabFocusReason);
    }

    implicitHeight: row.implicitHeight + 2 * Theme.gap4
    color: Theme.well
    Accessible.role: Accessible.Grouping
    Accessible.name: "Audition"

    RowLayout {
        id: row

        x: Theme.gap4
        y: Theme.gap4
        width: parent.width - 2 * Theme.gap4
        spacing: Theme.gap4

        PlayButton {
            id: play

            size: "large"
            what: "the voice of " + part.who
            sound: part.audition.loudspeaker.track === part.audition.track ? part.audition.loudspeaker.state : "idle"
            onClicked: part.audition.toggle()
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.gap3

            TextArea {
                id: words

                Layout.fillWidth: true
                label: "Words to speak"
                fromBook: true
                minimumLines: 2
                maximumLines: 6
                placeholder: part.audition.ownLine
                error: part.audition.problem
                onEdited: text => part.audition.setWords(text)
                Keys.onPressed: event => {
                    const enter = event.key === Qt.Key_Return || event.key === Qt.Key_Enter;
                    if (enter && event.modifiers & Qt.ControlModifier) {
                        part.audition.toggle();
                        event.accepted = true;
                    }
                }

                // Typing breaks a binding, and somebody else begins with an empty field.
                Binding {
                    words.text: part.audition.words
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.gap3

                FieldLabel {
                    Layout.fillWidth: false
                    text: "How"
                }

                Select {
                    Layout.fillWidth: true
                    label: "How"
                    labelHidden: true
                    options: part.audition.manners
                    value: part.audition.manner
                    onPicked: value => part.audition.setManner(value)
                }
            }

            Words {
                Layout.fillWidth: true
                visible: text !== ""
                text: part.audition.madeOf
                font: Theme.small
                color: Theme.soft
            }
        }
    }
}
