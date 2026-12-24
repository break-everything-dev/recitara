pragma ComponentBehavior: Bound
import QtQuick
import Recitara.Bridge
import Recitara.Ui

// Everybody who speaks, and how they sound: a list, and next to it the panel of one of them.
//
// Where there is no room for both, the list is all there is until somebody is opened. It then folds
// into a column of names, so that the next one is still only a click or an arrow key away.
FocusScope {
    id: page

    required property CastBridge bridge
    required property Navigation navigation
    required property Loudspeaker loudspeaker

    readonly property bool wide: width >= 920
    readonly property bool slim: !wide && bridge.chosen
    readonly property int side: wide ? Theme.gap6 : Theme.gap5

    Empty {
        x: page.side
        y: page.side
        width: page.width - 2 * page.side
        visible: page.bridge.nobody
        title: "Nobody is on stage yet"
        text: "The characters appear here once the book has been read for the first time."

        Button {
            look: "solid"
            text: "Go to the first reading"
            onClicked: page.navigation.openSection("text")
        }

        Button {
            text: "Bring voices from another book"
            onClicked: bring.open()
        }
    }

    Loaded {
        anchors.fill: parent
        visible: !page.bridge.nobody
        of: page.bridge
        what: "the cast"

        Item {
            id: stage

            readonly property int all: Math.min(width - 2 * page.side, 1440)
            readonly property int gap: page.wide ? page.side : Theme.gap4
            readonly property int panelWidth: page.wide ? Math.max(384, Math.min(464, all * 0.42)) : all - list.paper - gap

            CastList {
                id: list

                readonly property int paper: page.wide ? stage.all - stage.panelWidth - stage.gap : page.slim ? Math.min(216, stage.all * 0.32) : stage.all

                x: (stage.width - stage.all) / 2
                // The scroll bar lies in the gap between the two.
                width: paper + (page.wide || page.slim ? stage.gap : page.side)
                height: stage.height
                sheetWidth: paper
                margin: page.side
                focus: true
                slim: page.slim
                follows: page.wide || page.slim
                bridge: page.bridge
                loudspeaker: page.loudspeaker
                onBringWanted: bring.open()
                onPanelWanted: panel.take()
            }

            CharacterPanel {
                id: panel

                x: list.x + list.paper + stage.gap
                y: page.side
                width: stage.panelWidth
                height: stage.height - 2 * page.side
                visible: page.wide || page.slim
                bridge: page.bridge
                navigation: page.navigation
                onClosed: {
                    if (page.slim)
                        page.bridge.showAll();
                    list.take();
                }
            }

            DropArea {
                id: drop

                anchors.fill: parent
                keys: ["text/uri-list"]
                onEntered: drag => drag.accept(Qt.CopyAction)
                onPositionChanged: drag => drag.accept(Qt.CopyAction)
                onDropped: drop => {
                    drop.accept(Qt.CopyAction);
                    const file = drop.urls[0]?.toString() ?? "";
                    if (/\.(zip|json)$/i.test(file)) {
                        bring.open();
                        page.bridge.transfer.bringFile(file);
                    }
                }

                Rectangle {
                    anchors.centerIn: parent
                    visible: drop.containsDrag
                    width: invitation.implicitWidth + 2 * Theme.gap5
                    height: invitation.implicitHeight + 2 * Theme.gap4
                    radius: Theme.round
                    color: Theme.notice

                    Words {
                        id: invitation

                        anchors.centerIn: parent
                        text: "Let go of a saved cast here to bring its voices"
                        color: Theme.noticeWords
                        wrapMode: Text.NoWrap
                    }
                }
            }
        }
    }

    NewCharacterDialog {
        bridge: page.bridge.newcomer
    }

    BringVoicesDialog {
        id: bring

        bridge: page.bridge.transfer
    }
}
