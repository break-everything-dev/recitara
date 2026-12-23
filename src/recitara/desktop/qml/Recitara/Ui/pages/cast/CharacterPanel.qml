pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Everything about one voice: hear it, see why it is so, change it. Esc goes back to the list.
Rectangle {
    id: panel

    required property CastBridge bridge
    required property Navigation navigation

    readonly property CharacterBridge person: bridge.person

    readonly property string who: bridge.open

    signal closed

    // Takes over the keyboard from the list.
    function take() {
        audition.take();
    }

    color: Theme.page
    Accessible.role: Accessible.Pane
    Accessible.name: person.name
    Keys.onEscapePressed: closed()
    onWhoChanged: scroll.toTop()

    Scroll {
        id: scroll

        anchors.fill: parent
        anchors.topMargin: 6

        ColumnLayout {
            x: Theme.gap5
            y: Theme.gap5
            width: scroll.width - 2 * Theme.gap5
            spacing: Theme.gap5

            ColumnLayout {
                Layout.fillWidth: true
                spacing: Theme.gap2

                Heading {
                    Layout.fillWidth: true
                    text: panel.person.name
                    font: Theme.heading
                }

                Words {
                    Layout.fillWidth: true
                    text: panel.person.part
                    color: Theme.soft
                }

                Words {
                    Layout.fillWidth: true
                    visible: text !== ""
                    text: panel.person.summary
                }

                Button {
                    Layout.leftMargin: -10
                    size: "small"
                    look: "quiet"
                    symbol: "pencil"
                    text: panel.person.narrator ? "Edit names" : "Edit names and part"
                    onClicked: names.edit()
                }
            }

            AuditionBox {
                id: audition

                Layout.fillWidth: true
                audition: panel.person.audition
                who: panel.person.name
            }

            VoiceTimeline {
                Layout.fillWidth: true
                timeline: panel.person.timeline
                hue: panel.bridge.hue
            }

            VoiceAttributes {
                Layout.fillWidth: true
                voice: panel.person.voice
                onPlaceOpened: (chapter, start) => panel.navigation.openTextAt(chapter, start)
                onRevealed: item => scroll.reveal(item)
            }

            VoiceSearch {
                Layout.fillWidth: true
                voice: panel.person.voice
                audition: panel.person.audition
                locked: panel.person.locked
            }

            TraitList {
                Layout.fillWidth: true
                visible: traits.length > 0
                traits: panel.person.traits
                onPlaceOpened: (chapter, start) => panel.navigation.openTextAt(chapter, start)
            }

            CharacterOptions {
                Layout.fillWidth: true
                bridge: panel.bridge
            }

            Item {
                implicitHeight: 1
            }
        }
    }

    Rectangle {
        width: parent.width
        height: 6
        color: panel.bridge.hue < 0 ? Theme.solid : Theme.voiceEdge(panel.bridge.hue)
    }

    NamesDialog {
        id: names

        person: panel.person
    }
}
