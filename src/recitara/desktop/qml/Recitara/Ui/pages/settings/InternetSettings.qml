pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Whether Recitara may go online, what can be fetched in advance, and everybody it can contact.
Loaded {
    id: group

    required property InternetBridge bridge

    of: bridge
    what: "what is on this computer"

    ColumnLayout {
        width: group.width
        spacing: Theme.gap6

        Switch {
            Layout.fillWidth: true
            enabled: !group.bridge.fixed
            label: "Stay offline"
            hint: group.bridge.fixed ? "The environment variable RECITARA_OFFLINE decides this." : "Nobody is contacted. Recitara uses what is on this computer, and says so where that is not enough. Language models and speech servers on this computer can still be used."
            on: group.bridge.offline
            onToggled: on => group.bridge.setOffline(on)
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.gap3

            Heading {
                Layout.fillWidth: true
                text: "Download in advance"
            }

            Paragraph {
                Layout.fillWidth: true
                text: "Recitara fetches these when they are needed, and says so beforehand. With all of them here, books can be made without a connection."
                color: Theme.soft
            }

            Repeater {
                model: group.bridge.items

                DownloadRow {
                    Layout.fillWidth: true
                    bridge: group.bridge
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.gap3

            Heading {
                Layout.fillWidth: true
                text: "Everybody Recitara can contact"
            }

            Paragraph {
                Layout.fillWidth: true
                text: "Whoever is contacted learns the internet address of your connection and what is asked for. Where the text of a book is sent, it says so."
                color: Theme.soft
            }

            Repeater {
                model: group.bridge.hosts

                ColumnLayout {
                    id: contact

                    required property var modelData

                    Layout.fillWidth: true
                    spacing: 2

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.bottomMargin: Theme.gap2
                        implicitHeight: 1
                        color: Theme.hair
                    }

                    Flow {
                        Layout.fillWidth: true
                        spacing: Theme.gap2

                        Words {
                            text: contact.modelData.host
                            font: Theme.strong
                        }

                        Badge {
                            visible: contact.modelData.note !== ""
                            text: contact.modelData.note
                        }
                    }

                    Words {
                        Layout.fillWidth: true
                        text: contact.modelData.purpose
                    }

                    Words {
                        Layout.fillWidth: true
                        text: "When: " + contact.modelData.trigger
                        font: Theme.small
                        color: Theme.soft
                    }
                }
            }
        }
    }
}
