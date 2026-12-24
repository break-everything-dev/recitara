pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The first reading without a key: the user carries each question to a chat they already have,
// and the answer back.
Rectangle {
    id: desk

    required property ReadingBridge reading

    readonly property var question: reading.question
    readonly property int inset: Math.max(Theme.gap5, Math.min(Theme.gap7, Math.round(width * 0.04)))
    readonly property bool wide: width >= 680

    implicitHeight: column.y + column.implicitHeight + Theme.gap5
    color: Theme.page

    Rectangle {
        width: parent.width
        height: 6
        color: Theme.wait
    }

    Connections {
        target: desk.reading

        // Another question: the answer to the one before has done its work.
        function onChanged() {
            if (desk.question.number !== column.number) {
                column.number = desk.question.number ?? 0;
                answer.text = "";
                copied.stop();
            }
        }
    }

    Timer {
        id: copied

        interval: 3000
    }

    Timer {
        id: told

        interval: 3000
    }

    ColumnLayout {
        id: column

        property int number: 0

        x: desk.inset
        y: 6 + Theme.gap5
        width: parent.width - 2 * desk.inset
        spacing: Theme.gap5
        Component.onCompleted: number = desk.question.number ?? 0

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.gap1

            Heading {
                Layout.fillWidth: true
                text: "Question " + column.number + " is ready for you"
                font: Theme.heading
            }

            Paragraph {
                Layout.fillWidth: true
                text: "Your chat finds out who speaks and how. Recitara asks, you carry the question there and the answer back."
            }

            Problem {
                Layout.fillWidth: true
                Layout.topMargin: Theme.gap3
                visible: (desk.question.note ?? "") !== ""
                waits: true
                title: "The last question stays without an answer"
                text: desk.question.note ?? ""
            }
        }

        GridLayout {
            Layout.fillWidth: true
            columns: desk.wide ? 2 : 1
            columnSpacing: Theme.gap6
            rowSpacing: Theme.gap5

            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 2
                Layout.alignment: Qt.AlignTop
                spacing: Theme.gap3

                Heading {
                    Layout.fillWidth: true
                    text: "Take the question to your chat"
                }

                Words {
                    Layout.fillWidth: true
                    text: "Open a new conversation, paste the question and send it."
                }

                Button {
                    look: "solid"
                    symbol: copied.running ? "check" : "copy"
                    text: copied.running ? "Copied" : "Copy the question"
                    onClicked: {
                        desk.reading.copyQuestion();
                        copied.restart();
                        answer.forceActiveFocus(Qt.TabFocusReason);
                    }
                }

                Disclosure {
                    id: whole

                    Layout.fillWidth: true
                    label: desk.question.length ?? ""

                    Loader {
                        Layout.fillWidth: true
                        active: whole.open
                        sourceComponent: TextArea {
                            label: "The question"
                            labelHidden: true
                            editor.readOnly: true
                            text: desk.question.text ?? ""
                            maximumLines: 14
                        }
                    }
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 3
                Layout.alignment: Qt.AlignTop
                spacing: Theme.gap3

                Heading {
                    Layout.fillWidth: true
                    text: "Bring the whole answer back"
                }

                TextArea {
                    id: answer

                    Layout.fillWidth: true
                    label: "Paste the answer here"
                    minimumLines: 7
                    maximumLines: 7
                    enabled: !desk.reading.checking
                    editor.inputMethodHints: Qt.ImhNoPredictiveText
                }

                Problem {
                    Layout.fillWidth: true
                    visible: (desk.question.refused ?? "") !== "" && desk.reading.answerProblem === ""
                    title: "This answer cannot be used"
                    text: desk.question.refused ?? ""
                    action: told.running ? "Copied" : "Copy a message to your chat about it"
                    onActed: {
                        desk.reading.copyComplaint();
                        told.restart();
                    }
                }

                Problem {
                    Layout.fillWidth: true
                    visible: desk.reading.answerProblem !== ""
                    title: "The answer did not arrive"
                    text: desk.reading.answerProblem
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.gap4

                    Button {
                        look: "go"
                        text: desk.reading.checking ? "Checking the answer…" : "Hand in the answer"
                        busy: desk.reading.checking
                        enabled: !busy && answer.text.trim() !== ""
                        onClicked: desk.reading.answer(answer.text)
                    }

                    Words {
                        Layout.fillWidth: true
                        text: desk.reading.checking ? "This takes a moment." : "Then the next question comes, until the whole book has been read. If an answer cannot be used, you read here why."
                        font: Theme.small
                        color: Theme.soft
                    }
                }
            }
        }

        Words {
            Layout.fillWidth: true
            text: "You can stop whenever you like: answers are kept, and the reading goes on from there. If you prefer files, save the answer as " + (desk.question.file ?? "")
            font: Theme.small
            color: Theme.soft
            wrapMode: Text.WrapAtWordBoundaryOrAnywhere
        }
    }
}
