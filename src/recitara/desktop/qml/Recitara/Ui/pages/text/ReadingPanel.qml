pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The first reading: how to start it, how far it is, or what came of it.
ColumnLayout {
    id: panel

    required property ReadingBridge reading
    required property Navigation navigation

    readonly property bool asked: reading.question.number !== undefined

    spacing: Theme.gap4

    component Start: ColumnLayout {
        id: start

        required property string label

        spacing: Theme.gap4

        ModelPicker {
            Layout.fillWidth: true
            bridge: panel.reading.models
            navigation: panel.navigation
        }

        Problem {
            Layout.fillWidth: true
            visible: panel.reading.refusal !== ""
            title: "The reading did not start"
            text: panel.reading.refusal
        }

        Button {
            Layout.fillWidth: true
            look: "go"
            text: start.label
            busy: panel.reading.busy === "start"
            onClicked: panel.reading.start()
        }

        Button {
            size: "small"
            text: "Read only some chapters…"
            enabled: panel.reading.busy === ""
            onClicked: chapters.open()
        }
    }

    ChaptersDialog {
        id: chapters

        bridge: panel.reading.some
    }

    // ---- while it goes on ----

    JobStatus {
        Layout.fillWidth: true
        visible: panel.reading.working
        work: panel.reading.work
        detail: panel.reading.detail
        timeLeft: panel.reading.timeLeft
        share: panel.reading.share
        unknown: panel.reading.unsized
        stopping: panel.reading.stopping
        onStopped: panel.reading.stop()
    }

    Paragraph {
        Layout.fillWidth: true
        visible: panel.reading.working && !panel.asked
        text: "You can close the window. The reading goes on in the background."
        color: Theme.soft
    }

    // ---- before and after ----

    Heading {
        Layout.fillWidth: true
        visible: !panel.reading.working
        text: panel.reading.done ? "The book has been read" : "Find the voices"
        font: Theme.heading
    }

    Paragraph {
        Layout.fillWidth: true
        visible: !panel.reading.working && !panel.reading.done
        text: "Before anyone speaks, the whole book is read once: who is in it, who says what, in what mood and where. You can correct everything afterwards."
    }

    Paragraph {
        Layout.fillWidth: true
        visible: !panel.reading.working && !panel.reading.done && text !== ""
        text: panel.reading.partly
        font: Theme.strong
    }

    Problem {
        Layout.fillWidth: true
        visible: !panel.reading.working && panel.reading.failure !== ""
        title: "The last reading stopped"
        text: panel.reading.failure
    }

    Rectangle {
        readonly property bool warns: panel.reading.outcome.length > 1

        Layout.fillWidth: true
        implicitHeight: outcome.implicitHeight + (warns ? 2 * Theme.gap3 : 0)
        visible: !panel.reading.working && panel.reading.outcome.length > 0
        color: warns ? Theme.waitTint : "transparent"

        Rectangle {
            width: 4
            height: parent.height
            visible: parent.warns // qmllint disable missing-property
            color: Theme.wait
        }

        ColumnLayout {
            id: outcome

            x: panel.reading.outcome.length > 1 ? Theme.gap4 : 0
            y: panel.reading.outcome.length > 1 ? Theme.gap3 : 0
            width: parent.width - 2 * x
            spacing: Theme.gap1

            Repeater {
                model: panel.reading.outcome

                Words {
                    required property string modelData

                    Layout.fillWidth: true
                    text: modelData
                    color: panel.reading.outcome.length > 1 ? Theme.ink : Theme.soft
                }
            }
        }
    }

    Paragraph {
        Layout.fillWidth: true
        visible: !panel.reading.working && panel.reading.done
        text: panel.reading.reader
    }

    Button {
        visible: !panel.reading.working && panel.reading.done
        look: "solid"
        text: "Meet the cast"
        onClicked: panel.navigation.openSection("cast")
    }

    Disclosure {
        id: again

        Layout.fillWidth: true
        visible: !panel.reading.working && panel.reading.done
        label: "Read it again"

        Paragraph {
            Layout.fillWidth: true
            text: "Another model may see more. Everything you decided yourself is kept."
            color: Theme.soft
        }

        Loader {
            Layout.fillWidth: true
            active: again.open
            sourceComponent: Start {
                label: "Read it again"
            }
        }
    }

    Loader {
        Layout.fillWidth: true
        active: panel.reading.ready && !panel.reading.working && !panel.reading.done
        visible: active
        sourceComponent: Start {
            label: "Read the book"
        }
    }
}
