pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Bridge
import Recitara.Ui

// What is in the file and will not be heard, by the reason why, with the exact words.
ColumnLayout {
    id: omissions

    required property TextBridge bridge

    spacing: Theme.gap3

    Loading {
        visible: !omissions.bridge.omissionsKnown && omissions.bridge.omissionsProblem === ""
        what: "what is left out"
    }

    Problem {
        Layout.fillWidth: true
        visible: omissions.bridge.omissionsProblem !== ""
        title: "Could not fetch what is left out"
        text: omissions.bridge.omissionsProblem
        action: "Try again"
        onActed: omissions.bridge.reload()
    }

    Paragraph {
        Layout.fillWidth: true
        visible: omissions.bridge.omissionsKnown
        text: omissions.bridge.omissions.length === 0 ? "Nothing. Everything in the file is part of the reading." : "These passages are in the file but do not belong to the story. Open a group to see the exact words."
        color: Theme.soft
    }

    Repeater {
        model: omissions.bridge.omissions

        ColumnLayout {
            id: group

            required property var modelData

            Layout.fillWidth: true
            spacing: Theme.gap3

            Rectangle {
                Layout.fillWidth: true
                implicitHeight: 1
                color: Theme.hair
            }

            Disclosure {
                id: words

                Layout.fillWidth: true
                label: group.modelData.title
                note: group.modelData.count
                told: group.modelData.told

                Words {
                    Layout.fillWidth: true
                    text: group.modelData.why
                    color: Theme.soft
                }

                Loader {
                    Layout.fillWidth: true
                    active: words.open
                    visible: active
                    sourceComponent: ListView {
                        id: list

                        implicitHeight: Math.min(288, contentHeight)
                        model: omissions.bridge.passages(group.modelData.reason)
                        interactive: false
                        clip: true
                        reuseItems: true

                        Wheel {
                            view: list
                        }

                        T.ScrollBar.vertical: ScrollBar {}

                        delegate: RowLayout {
                            id: passage

                            required property var modelData

                            width: list.width - Theme.gap4
                            spacing: Theme.gap3

                            Words {
                                Layout.alignment: Qt.AlignTop
                                Layout.preferredWidth: Theme.sized(88)
                                Layout.topMargin: Theme.gap2 + 3
                                text: passage.modelData.place
                                font: Theme.small
                                color: Theme.soft
                            }

                            Words {
                                Layout.fillWidth: true
                                Layout.topMargin: Theme.gap2
                                Layout.bottomMargin: Theme.gap2
                                text: passage.modelData.text
                                font.family: Theme.bookFamily
                                font.pixelSize: Theme.sized(15)
                                lineHeight: Theme.bookLine
                                wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                            }
                        }
                    }
                }
            }
        }
    }

    Words {
        Layout.fillWidth: true
        visible: text !== ""
        text: omissions.bridge.passedOver
    }
}
