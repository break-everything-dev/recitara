pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The few decisions before the recording, one button that leads to finished files, and the studio
// while the work is going on.
FocusScope {
    id: page

    required property MakeBridge bridge
    required property Navigation navigation
    required property Loudspeaker loudspeaker

    readonly property bool working: bridge.studio.working
    // Below this width there is no room beside the choices. The button would be screens away, so
    // it goes into a bar along the lower edge.
    readonly property bool narrow: width < Theme.sized(860)
    readonly property int side: width < 1000 ? Theme.gap5 : Theme.gap6
    readonly property int panelWidth: Math.max(Theme.sized(288), Math.min(Theme.sized(368), Math.round(width * 0.31)))
    readonly property int sheetWidth: Math.min(736, width - 2 * side - (narrow ? 0 : panelWidth + side))
    // Both columns together stand in the middle of a wide window.
    readonly property int start: Math.max(side, Math.round((width - sheetWidth - (narrow ? 0 : panelWidth + side)) / 2))

    component Panel: ColumnLayout {
        id: panel

        property bool withAction: false

        spacing: Theme.gap6

        MakeNews {
            Layout.fillWidth: true
            visible: any && !page.working
            bridge: page.bridge
        }

        MakeAction {
            Layout.fillWidth: true
            visible: panel.withAction && !page.working
            bridge: page.bridge
            onListenWanted: page.navigation.openSection("listen")
        }

        // In a small window it stands at the top of the page, and not below all the choices.
        Loader {
            Layout.fillWidth: true
            Layout.topMargin: -Theme.gap4
            active: panel.withAction && !page.working && page.bridge.partly.ready
            visible: active && item.any // qmllint disable missing-property
            sourceComponent: Partly {}
        }

        ColumnLayout {
            Layout.fillWidth: true
            visible: page.bridge.doubts !== "" && !page.working
            spacing: Theme.gap1

            Words {
                Layout.fillWidth: true
                text: page.bridge.doubts + " You can also check later: only what you change is recorded again."
                color: Theme.soft
            }

            Link {
                text: "Check the script first"
                onClicked: page.navigation.openSection("script")
            }
        }

        MakeChapters {
            Layout.fillWidth: true
            bridge: page.bridge
            loudspeaker: page.loudspeaker
        }
    }

    component Partly: MakePartly {
        bridge: page.bridge.partly
        busy: page.bridge.busy
        onChaptersWanted: chapters.open()
        onAgainWanted: again.open()
    }

    // Here and not beside their buttons, which move when the window becomes narrow.
    ChaptersDialog {
        id: chapters

        bridge: page.bridge.partly.some
    }

    ConfirmDialog {
        id: again

        title: "Record the whole book again?"
        text: page.bridge.partly.beforeStartingOver
        yes: "Record it all again"
        no: "Keep the recording"
        onAgreed: page.bridge.partly.startOver()
    }

    component Choices: ColumnLayout {
        spacing: Theme.gap7

        ColumnLayout {
            Layout.fillWidth: true
            visible: page.bridge.unread
            spacing: Theme.gap3

            Heading {
                Layout.fillWidth: true
                text: "The first reading"
            }

            ModelPicker {
                Layout.fillWidth: true
                bridge: page.bridge.model
                navigation: page.navigation
            }
        }

        MakeChoices {
            Layout.fillWidth: true
            bridge: page.bridge.choices
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.gap3

            Heading {
                Layout.fillWidth: true
                text: "Where the voices come from"
            }

            EnginePicker {
                Layout.fillWidth: true
                bridge: page.bridge.engine
                navigation: page.navigation
            }
        }

        MakeFiles {
            Layout.fillWidth: true
            bridge: page.bridge.choices
            folder: page.bridge.folder
            onFolderWanted: page.bridge.openFolder()
        }

        MoreSettings {
            Layout.fillWidth: true
            bridge: page.bridge.more
        }
    }

    Loaded {
        anchors.fill: parent
        of: page.bridge
        what: "the recording"

        Item {
            Scroll {
                id: scroll

                width: parent.width
                height: parent.height - (lowerEdge.visible ? lowerEdge.height : 0)
                focus: true

                Item {
                    width: scroll.width
                    height: column.y + column.height + Theme.gap6

                    ColumnLayout {
                        id: column

                        x: page.start
                        y: page.side
                        width: page.sheetWidth
                        spacing: Theme.gap6

                        Rectangle {
                            id: sheet

                            readonly property int inset: width < 620 ? Theme.gap5 : Theme.gap7

                            Layout.fillWidth: true
                            implicitHeight: content.implicitHeight + Theme.gap6 + Theme.gap7
                            color: Theme.page

                            ColumnLayout {
                                id: content

                                x: sheet.inset
                                y: Theme.gap6
                                width: parent.width - 2 * sheet.inset
                                spacing: Theme.gap7

                                Heading {
                                    Layout.fillWidth: true
                                    visible: !page.working
                                    level: 1
                                    text: "Make the audiobook"
                                }

                                Loader {
                                    Layout.fillWidth: true
                                    Layout.topMargin: -Theme.gap5
                                    active: page.narrow && !page.working && page.bridge.partly.ready
                                    visible: active && item.any // qmllint disable missing-property
                                    sourceComponent: Partly {}
                                }

                                Loader {
                                    Layout.fillWidth: true
                                    active: page.working
                                    visible: active
                                    sourceComponent: Studio {
                                        bridge: page.bridge.studio
                                        onAnswerWanted: page.navigation.openSection("text")
                                    }
                                }

                                Loader {
                                    Layout.fillWidth: true
                                    active: !page.working
                                    visible: active
                                    sourceComponent: Choices {}
                                }

                                Disclosure {
                                    Layout.fillWidth: true
                                    visible: page.working
                                    label: "Choices for this recording"

                                    Words {
                                        Layout.fillWidth: true
                                        text: "Changes count from the next chapter on."
                                        color: Theme.soft
                                    }

                                    Loader {
                                        Layout.fillWidth: true
                                        Layout.topMargin: Theme.gap4
                                        active: page.working
                                        sourceComponent: Choices {}
                                    }
                                }

                                SingleSteps {
                                    Layout.fillWidth: true
                                    visible: !page.working
                                    bridge: page.bridge
                                    onReadingWanted: page.navigation.openSection("text")
                                    onPastWanted: page.navigation.openSettings("work")
                                }
                            }
                        }

                        Loader {
                            Layout.fillWidth: true
                            active: page.narrow
                            visible: active
                            sourceComponent: Panel {}
                        }
                    }
                }
            }

            Loader {
                x: page.start + page.sheetWidth + page.side
                width: page.panelWidth
                height: parent.height
                active: !page.narrow
                sourceComponent: Scroll {
                    id: beside

                    bar.visible: false

                    Item {
                        width: beside.width
                        height: panel.y + panel.height + Theme.gap6

                        Panel {
                            id: panel

                            y: page.side
                            width: parent.width
                            withAction: true
                        }
                    }
                }
            }

            Rectangle {
                id: lowerEdge

                anchors.bottom: parent.bottom
                width: parent.width
                height: flatAction.implicitHeight + 2 * Theme.gap3
                visible: page.narrow && !page.working
                color: Theme.page

                Rectangle {
                    width: parent.width
                    height: 1
                    color: Theme.hair
                }

                MakeAction {
                    id: flatAction

                    anchors.verticalCenter: parent.verticalCenter
                    x: page.side
                    width: parent.width - 2 * page.side
                    flat: true
                    bridge: page.bridge
                    onListenWanted: page.navigation.openSection("listen")
                }
            }
        }
    }
}
