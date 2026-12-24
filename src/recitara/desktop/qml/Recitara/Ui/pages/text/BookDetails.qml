pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Title, author and cover: what will be written into the audio files.
Dialog {
    id: dialog

    required property BookDetailsBridge bridge

    // A new picture, until it is saved.
    property url picture
    property var said: ({})
    readonly property bool complete: (said.title ?? "").trim() !== ""

    function _save() {
        if (complete)
            bridge.save(said, picture);
    }

    title: "About this book"
    onAboutToShow: {
        picture = "";
        const now = {};
        for (const field of bridge.fields)
            now[field.name] = field.value;
        said = now;
        fields.model = bridge.fields;
        bridge.open();
    }
    onOpened: fields.itemAt(0)?.forceActiveFocus(Qt.TabFocusReason)

    Connections {
        target: dialog.bridge

        function onSaved() {
            dialog.close();
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.gap5

        ColumnLayout {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            spacing: Theme.gap4

            Repeater {
                id: fields

                TextField {
                    required property var modelData

                    Layout.fillWidth: true
                    label: modelData.label
                    text: modelData.value
                    error: modelData.name === "title" && !dialog.complete ? "A book needs a title." : ""
                    onEdited: text => {
                        const changed = Object.assign({}, dialog.said);
                        changed[modelData.name] = text;
                        dialog.said = changed;
                    }
                    onAccepted: dialog._save()
                }
            }
        }

        ColumnLayout {
            Layout.alignment: Qt.AlignTop
            Layout.preferredWidth: 160
            spacing: Theme.gap2

            FieldLabel {
                text: "Cover picture"
            }

            Rectangle {
                Layout.fillWidth: true
                implicitHeight: 208
                color: Theme.well
                border.width: drop.containsDrag ? 3 : 1
                border.color: drop.containsDrag ? Theme.focus : Theme.edge

                Image {
                    id: shown

                    anchors.fill: parent
                    anchors.margins: 1
                    source: dialog.picture.toString() !== "" ? dialog.picture : dialog.bridge.cover
                    sourceSize.height: 2 * 208
                    fillMode: Image.PreserveAspectFit
                    asynchronous: true
                    Accessible.role: Accessible.Graphic
                    Accessible.name: "The cover"
                }

                Words {
                    anchors.fill: parent
                    anchors.margins: Theme.gap3
                    visible: shown.status !== Image.Ready
                    text: shown.status === Image.Error ? "This file is not a picture that can be read." : "None yet. Drop a picture here."
                    font: Theme.small
                    color: Theme.soft
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }

                DropArea {
                    id: drop

                    anchors.fill: parent
                    onEntered: drag => drag.accepted = drag.hasUrls && dialog.bridge.isPicture(drag.urls[0])
                    onPositionChanged: drag => drag.accept(Qt.CopyAction)
                    onDropped: event => {
                        event.accept(Qt.CopyAction);
                        dialog.picture = event.urls[0];
                    }
                }
            }

            Button {
                Layout.fillWidth: true
                size: "small"
                symbol: "image"
                text: "Choose a picture"
                onClicked: files.open()
            }
        }
    }

    FileDialog {
        id: files

        title: "Choose a cover"
        nameFilters: ["Pictures (*.jpg *.jpeg *.png)"]
        onAccepted: dialog.picture = selectedFile
    }

    answers: [
        Button {
            text: "Cancel"
            look: "quiet"
            onClicked: dialog.close()
        },
        Button {
            text: "Save details"
            look: "solid"
            busy: dialog.bridge.busy === "save"
            enabled: !busy && dialog.complete
            onClicked: dialog._save()
        }
    ]
}
