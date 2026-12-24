pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Bridge
import Recitara.Ui

// In the right margin: a scene or a sound, with the reason why it is there. The whole note
// answers to the mouse; only the play buttons keep their own press.
T.Button {
    id: note

    required property string subject
    required property string kind
    required property real at
    required property string title
    required property string about
    required property var sounds
    required property string label
    required property Loudspeaker loudspeaker

    readonly property bool scene: kind === "scene"

    signal soundPressed(string sound, bool loop)
    signal measured(string note, real height)

    y: at
    implicitHeight: column.implicitHeight
    padding: 0
    leftPadding: Theme.gap4
    hoverEnabled: true
    Accessible.name: label
    Accessible.description: about
    onImplicitHeightChanged: measured(subject, implicitHeight)
    Component.onCompleted: measured(subject, implicitHeight)

    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }

    background: Item {
        Rectangle {
            width: note.scene ? 4 : 2
            height: parent.height
            color: note.hovered ? Theme.ink : note.scene ? Theme.sound : Theme.edge
        }
    }

    contentItem: Item {
        ColumnLayout {
            id: column

            width: parent.width
            spacing: 0

            Item {
                Layout.fillWidth: true
                implicitHeight: title.implicitHeight
                visible: note.scene

                Heading {
                    id: title

                    width: parent.width - 20
                    text: note.title
                    font: Theme.title(Theme.textM)
                    tightness: 1.3
                    Accessible.ignored: true
                }

                Icon {
                    x: title.contentWidth + 7
                    y: parent.height - height - 4
                    name: "pencil"
                    size: 13
                    color: note.hovered ? Theme.ink : Theme.soft
                }
            }

            Words {
                Layout.fillWidth: true
                visible: text !== ""
                text: note.about
                font: Theme.small
                lineHeight: 1.15
                color: Theme.soft
            }

            Repeater {
                model: note.sounds

                RowLayout {
                    id: heard

                    required property var modelData
                    readonly property string track: "sound " + modelData.sound

                    Layout.fillWidth: true
                    Layout.topMargin: note.scene ? Theme.gap3 : 0
                    spacing: Theme.gap3

                    PlayButton {
                        size: "small"
                        what: heard.modelData.sound
                        sound: note.loudspeaker.track === heard.track ? note.loudspeaker.state : "idle"
                        onClicked: note.soundPressed(heard.modelData.sound, heard.modelData.loop)
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 0

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6

                            Words {
                                Layout.fillWidth: true
                                Layout.maximumWidth: implicitWidth + 1
                                text: heard.modelData.name
                                font: Theme.smallStrong
                                lineHeight: 1.15
                            }

                            Icon {
                                Layout.alignment: Qt.AlignBottom
                                Layout.bottomMargin: 4
                                visible: !note.scene
                                name: "pencil"
                                size: 13
                                color: note.hovered ? Theme.ink : Theme.soft
                            }
                        }

                        Words {
                            Layout.fillWidth: true
                            visible: text !== ""
                            text: heard.modelData.level
                            font: Theme.small
                            lineHeight: 1.15
                            color: Theme.soft
                        }

                        Words {
                            Layout.fillWidth: true
                            visible: text !== ""
                            text: heard.modelData.reason
                            font: Theme.small
                            lineHeight: 1.15
                            color: Theme.soft
                        }

                        BasisLabel {
                            basis: heard.modelData.basis
                        }
                    }
                }
            }

            Words {
                Layout.fillWidth: true
                visible: note.scene && note.sounds.length === 0
                text: "No background sound."
                font: Theme.small
                color: Theme.soft
            }
        }
    }

    FocusRing {
        shown: note.visualFocus
        corner: 0
        distance: 4
    }
}
