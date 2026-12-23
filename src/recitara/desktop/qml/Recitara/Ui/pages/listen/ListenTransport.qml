import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The controls of the player, always at hand along the lower edge.
Rectangle {
    id: transport

    required property ListenBridge bridge
    required property Loudspeaker loudspeaker

    readonly property bool narrow: width < Theme.sized(860)
    // With large letters in a small window, chapters are only chosen from the list above the text.
    readonly property bool turns: (bridge.hasPrevious || bridge.hasNext) && width >= Theme.sized(620)
    property alias playButton: play
    readonly property bool on: bridge.state !== "idle"

    implicitHeight: Math.max(84, row.implicitHeight + 2 * Theme.gap2)
    color: Theme.page
    Accessible.role: Accessible.ToolBar
    Accessible.name: "Player"

    Rectangle {
        width: parent.width
        height: 1
        color: Theme.hair
    }

    RowLayout {
        id: row

        anchors.fill: parent
        anchors.leftMargin: transport.narrow ? Theme.gap4 : Theme.gap6
        anchors.rightMargin: transport.narrow ? Theme.gap4 : Theme.gap6
        spacing: transport.narrow ? Theme.gap4 : Theme.gap5

        RowLayout {
            spacing: Theme.gap1

            IconButton {
                visible: transport.turns
                enabled: transport.bridge.hasPrevious
                label: "The chapter before"
                keys: "P"
                symbol: "skip-back"
                onClicked: transport.bridge.go(-1)
            }

            IconButton {
                enabled: transport.on
                label: "Back 10 seconds"
                keys: "←"
                symbol: "rotate-ccw"
                onClicked: transport.bridge.skip(-1)
            }

            PlayButton {
                id: play

                size: "large"
                what: transport.bridge.name
                sound: transport.bridge.state
                onClicked: transport.bridge.playOrPause()
            }

            IconButton {
                enabled: transport.on
                label: "Forward 10 seconds"
                keys: "→"
                symbol: "rotate-cw"
                onClicked: transport.bridge.skip(1)
            }

            IconButton {
                visible: transport.turns
                enabled: transport.bridge.hasNext
                label: "The next chapter"
                keys: "N"
                symbol: "skip-forward"
                onClicked: transport.bridge.go(1)
            }
        }

        ColumnLayout {
            spacing: 0

            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.gap4

                Words {
                    Layout.fillWidth: true
                    text: transport.bridge.name
                    font: Theme.strong
                    wrapMode: Text.NoWrap
                    elide: Text.ElideRight
                }

                Words {
                    text: transport.bridge.clock(transport.bridge.position)
                    font: Theme.numbers
                    color: Theme.soft
                    wrapMode: Text.NoWrap
                }
            }

            SeekBar {
                Layout.fillWidth: true
                label: "Position in the chapter"
                at: transport.bridge.position
                duration: transport.bridge.duration
                flags: transport.bridge.flags
                clock: moment => transport.bridge.clock(moment)
                onSought: moment => transport.bridge.seek(moment)
            }
        }

        RowLayout {
            spacing: 0

            IconButton {
                label: transport.loudspeaker.muted ? "Sound on" : "Sound off"
                keys: "M"
                symbol: transport.loudspeaker.muted || transport.loudspeaker.volume === 0 ? "volume-x" : "volume-2"
                color: transport.loudspeaker.warning !== "" ? Theme.wait : Theme.ink
                onClicked: transport.loudspeaker.toggleMuted()
            }

            Slider {
                Layout.fillWidth: false
                Layout.preferredWidth: transport.narrow ? 64 : 96
                label: "Volume"
                labelHidden: true
                value: transport.loudspeaker.muted ? 0 : transport.loudspeaker.volume
                onEdited: value => transport.loudspeaker.setVolume(value)
                onSettled: value => transport.loudspeaker.setVolume(value)
            }
        }

        Select {
            Layout.fillWidth: false
            Layout.preferredWidth: Theme.sized(88)
            label: "Speed"
            labelHidden: transport.narrow
            small: true
            options: transport.bridge.rates
            value: transport.loudspeaker.rate
            onPicked: value => transport.loudspeaker.setRate(value)
        }
    }
}
