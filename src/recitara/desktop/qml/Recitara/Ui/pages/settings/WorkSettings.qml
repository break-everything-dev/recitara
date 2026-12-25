pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// What is being done for any book, what was done with its result or the reason why it stopped, and
// the service that does it.
ColumnLayout {
    id: group

    required property WorkBridge bridge

    spacing: Theme.gap6

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.gap4

        Heading {
            Layout.fillWidth: true
            text: "Now"
        }

        Words {
            Layout.fillWidth: true
            visible: group.bridge.idle
            text: "Nothing is being worked on."
            color: Theme.soft
        }

        Repeater {
            model: group.bridge.active

            JobStatus {
                required property string job
                required property bool unsized
                required detail
                required timeLeft
                required share
                required waiting
                required stopping

                Layout.fillWidth: true
                unknown: unsized
                onStopped: group.bridge.stop(job)
            }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.gap2

        Heading {
            Layout.fillWidth: true
            text: "The background service"
        }

        Paragraph {
            Layout.fillWidth: true
            text: group.bridge.service
            color: Theme.soft
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: Theme.gap1
            spacing: Theme.gap3

            Button {
                visible: group.bridge.running
                size: "small"
                text: group.bridge.beforeEnding === "" ? "End it" : "End it…"
                busy: group.bridge.busy === "end"
                Accessible.name: "End the background service"
                onClicked: group.bridge.beforeEnding === "" ? group.bridge.end() : ending.open()
            }

            Button {
                visible: !group.bridge.running
                size: "small"
                text: "Start it"
                busy: group.bridge.busy === "begin"
                Accessible.name: "Start the background service"
                onClicked: group.bridge.begin()
            }

            Words {
                Layout.fillWidth: true
                visible: group.bridge.running
                text: "The window stays open. It starts again when it is needed."
                font: Theme.small
                color: Theme.soft
            }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Theme.gap3

        Heading {
            Layout.fillWidth: true
            text: "Before"
        }

        Words {
            Layout.fillWidth: true
            visible: !group.bridge.anyPast
            text: "Nothing has been done yet."
            color: Theme.soft
        }

        Repeater {
            model: group.bridge.past

            ColumnLayout {
                id: done

                required property string heading
                required property string when
                required property string text
                required property bool failed

                Layout.fillWidth: true
                spacing: 2

                Rectangle {
                    Layout.fillWidth: true
                    Layout.bottomMargin: Theme.gap2
                    implicitHeight: 1
                    color: Theme.hair
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.gap4

                    Words {
                        Layout.fillWidth: true
                        text: done.heading
                        font: Theme.strong
                    }

                    Words {
                        text: done.when
                        font: Theme.small
                        color: Theme.soft
                        wrapMode: Text.NoWrap
                    }
                }

                Words {
                    Layout.fillWidth: true
                    visible: text !== ""
                    text: done.text
                    color: done.failed ? Theme.stop : Theme.soft
                }
            }
        }

        Button {
            visible: group.bridge.older > 0
            size: "small"
            text: "Show " + group.bridge.older + " more"
            onClicked: group.bridge.showOlder()
        }
    }

    ConfirmDialog {
        id: ending

        title: "End the background service?"
        text: group.bridge.beforeEnding
        yes: "Stop the work and end it"
        no: "Let it go on"
        onAgreed: group.bridge.end()
    }
}
