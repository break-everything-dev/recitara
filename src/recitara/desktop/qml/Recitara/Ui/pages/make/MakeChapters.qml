pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Every chapter: whether it is recorded, how long it is, and a button to hear it.
ColumnLayout {
    id: list

    required property MakeBridge bridge
    required property Loudspeaker loudspeaker

    spacing: 0

    Heading {
        Layout.fillWidth: true
        Layout.bottomMargin: Theme.gap2
        text: "Chapters"
    }

    Repeater {
        model: list.bridge.chapters

        Item {
            id: row

            required property int chapter
            required property string name
            required property string symbol
            required property string note
            required property bool done
            required property bool live
            required property string track

            Layout.fillWidth: true
            implicitHeight: Theme.sized(44)
            Accessible.role: Accessible.ListItem
            Accessible.name: name + (note !== "" ? ", " + note : "")

            Rectangle {
                width: parent.width
                height: 1
                color: Qt.alpha(Theme.ink, 0.14)
            }

            RowLayout {
                anchors.fill: parent
                spacing: Theme.gap3

                Item {
                    implicitWidth: 20
                    implicitHeight: 20

                    Icon {
                        name: row.symbol
                        size: 20
                        color: row.done ? Theme.go : Theme.soft
                    }

                    // The red lamp above the door of a studio.
                    Rectangle {
                        anchors.centerIn: parent
                        visible: row.live
                        width: 12
                        height: 12
                        radius: 6
                        color: Theme.stop

                        SequentialAnimation on opacity {
                            running: row.live && !Theme.still
                            loops: Animation.Infinite
                            alwaysRunToEnd: true
                            NumberAnimation {
                                to: 0.45
                                duration: 1400
                                easing.type: Easing.InOutSine
                            }
                            NumberAnimation {
                                to: 1
                                duration: 1400
                                easing.type: Easing.InOutSine
                            }
                        }
                    }
                }

                Words {
                    Layout.fillWidth: true
                    text: row.name
                    font: row.live ? Theme.strong : Theme.body
                    wrapMode: Text.NoWrap
                    elide: Text.ElideRight
                    Accessible.ignored: true
                }

                Words {
                    text: row.note
                    color: Theme.soft
                    wrapMode: Text.NoWrap
                    Accessible.ignored: true
                }

                PlayButton {
                    visible: row.track !== ""
                    size: "small"
                    what: row.name
                    sound: list.loudspeaker.track === row.track ? list.loudspeaker.state : "idle"
                    onClicked: list.bridge.hear(row.chapter)
                }
            }
        }
    }
}
