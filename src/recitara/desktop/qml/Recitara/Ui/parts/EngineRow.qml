pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// One speech engine: what it is good for, what it needs, and the way to get it.
Rectangle {
    id: row

    required property string engine
    required property string name
    required property string summary
    required property string bestFor
    required property string needs
    required property string licence
    required property string homepage
    required property bool recommended
    required property var badges
    required property bool usable
    required property string obstacle
    required property string keyPage
    required property bool ownServer
    required property string install
    required property bool removable
    required property bool installing
    required property bool waiting
    required property string work
    required property string detail
    required property real share
    required property bool unsized
    required property string timeLeft
    required property string failure
    required property string track

    required property EngineChoice bridge
    required property bool chosen
    property bool reachable: chosen
    property bool keysAreHere: false
    readonly property alias radio: radio

    signal stepped(int by)
    signal keyWanted
    signal removed
    signal trialWanted

    implicitHeight: column.implicitHeight + 2 * Theme.gap4
    color: chosen ? Theme.well : "transparent"

    Rectangle {
        width: parent.width
        height: 1
        color: Theme.hair
    }

    Rectangle {
        visible: row.chosen
        width: 4
        height: parent.height
        color: Theme.solid
    }

    ColumnLayout {
        id: column

        x: Theme.gap4
        y: Theme.gap4
        width: parent.width - 2 * Theme.gap4
        spacing: Theme.gap1

        Flow {
            Layout.fillWidth: true
            spacing: Theme.gap2

            Radio {
                id: radio

                rightPadding: Theme.gap2
                text: row.name
                font: Theme.largeStrong
                enabled: row.usable
                on: row.chosen
                reachable: row.reachable
                Accessible.description: row.summary + " " + row.obstacle
                onChosen: row.bridge.choose(row.engine)
                onStepped: by => row.stepped(by)
            }

            Badge {
                y: (radio.height - height) / 2
                visible: row.recommended
                strong: true
                text: "Recommended"
            }

            Repeater {
                model: row.badges

                Badge {
                    required property string modelData

                    y: (radio.height - height) / 2
                    text: modelData
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 20 + Theme.gap3
            spacing: Theme.gap1

            Words {
                Layout.fillWidth: true
                text: row.summary
            }

            Words {
                Layout.fillWidth: true
                visible: row.bestFor !== ""
                text: "Best for: " + row.bestFor
                color: Theme.soft
            }

            Words {
                Layout.fillWidth: true
                text: "Needs: " + row.needs + "."
                color: Theme.soft
            }

            Words {
                Layout.fillWidth: true
                text: "Licence: " + row.licence
                color: Theme.soft
            }

            Words {
                Layout.fillWidth: true
                Layout.topMargin: Theme.gap1
                visible: text !== "" && !(row.ownServer && row.usable)
                text: row.obstacle
                color: Theme.wait
            }

            Loader {
                Layout.fillWidth: true
                Layout.topMargin: Theme.gap2
                active: row.ownServer
                visible: active
                sourceComponent: SpeechServer {
                    bridge: row.bridge
                }
            }

            Loader {
                Layout.fillWidth: true
                Layout.topMargin: Theme.gap2
                active: row.installing
                visible: active
                sourceComponent: JobStatus {
                    work: row.work
                    detail: row.detail
                    share: row.share
                    unknown: row.unsized
                    waiting: row.waiting
                    timeLeft: row.timeLeft
                    onStopped: {
                        stopping = true;
                        row.bridge.stopInstalling(row.engine);
                    }
                }
            }

            Problem {
                Layout.fillWidth: true
                Layout.topMargin: Theme.gap2
                visible: row.failure !== ""
                title: "It was not installed"
                text: row.failure
            }

            Flow {
                Layout.fillWidth: true
                Layout.topMargin: Theme.gap2
                spacing: Theme.gap2

                Button {
                    visible: row.install !== ""
                    size: "small"
                    symbol: "download"
                    text: row.failure !== "" ? "Try to install it again" : row.install
                    busy: row.bridge.busy === "install " + row.engine
                    onClicked: row.bridge.install(row.engine)
                }

                Button {
                    visible: row.keyPage !== ""
                    size: "small"
                    symbol: "key-round"
                    text: row.keysAreHere ? "Enter the key" : "Enter the key in the settings"
                    onClicked: row.keyWanted()
                }

                Button {
                    visible: row.keyPage !== ""
                    size: "small"
                    look: "quiet"
                    symbol: "external-link"
                    text: "Get a key"
                    tip: row.keyPage
                    onClicked: Qt.openUrlExternally(row.keyPage)
                }

                PlayButton {
                    visible: row.usable
                    size: "small"
                    text: "Hear it"
                    what: row.name
                    sound: row.bridge.loudspeaker.track === row.track ? row.bridge.loudspeaker.state : "idle"
                    onClicked: row.bridge.hear(row.engine)
                }

                Button {
                    visible: row.usable
                    size: "small"
                    text: "Try your own words…"
                    Accessible.name: "Try your own words with " + row.name
                    onClicked: row.trialWanted()
                }

                Button {
                    visible: row.homepage !== ""
                    size: "small"
                    look: "quiet"
                    symbol: "external-link"
                    text: "Website"
                    tip: row.homepage
                    Accessible.name: "Website of " + row.name
                    onClicked: Qt.openUrlExternally(row.homepage)
                }

                Button {
                    visible: row.removable
                    size: "small"
                    look: "quiet"
                    symbol: "trash"
                    text: "Remove…"
                    busy: row.bridge.busy === "remove " + row.engine
                    Accessible.name: "Remove " + row.name
                    onClicked: row.removed()
                }
            }
        }
    }
}
