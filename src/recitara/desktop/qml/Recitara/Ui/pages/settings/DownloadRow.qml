pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Something that can be fetched in advance: what it is, how much, from whom, and how far it is.
ColumnLayout {
    id: row

    required property string item
    required property string name
    required property string about
    required property string source
    required property string status
    required property bool here
    required property bool working
    required property bool waiting
    required property string work
    required property string detail
    required property real share
    required property bool unsized
    required property string timeLeft
    required property string failure

    required property InternetBridge bridge

    spacing: Theme.gap2

    Rectangle {
        Layout.fillWidth: true
        implicitHeight: 1
        color: Theme.hair
    }

    GridLayout {
        Layout.fillWidth: true
        columns: width < 460 ? 1 : 2
        columnSpacing: Theme.gap4
        rowSpacing: Theme.gap2

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2

            Words {
                Layout.fillWidth: true
                text: row.name
                font: Theme.strong
            }

            Words {
                Layout.fillWidth: true
                text: row.about + " " + row.source
                color: Theme.soft
            }

            Words {
                Layout.fillWidth: true
                visible: text !== "" && !row.here
                text: row.status
                font: Theme.small
                color: Theme.soft
            }
        }

        Row {
            visible: row.here
            spacing: Theme.gap2

            Icon {
                anchors.verticalCenter: parent.verticalCenter
                name: "circle-check"
                color: Theme.go
            }

            Words {
                text: "Here"
                wrapMode: Text.NoWrap
            }
        }

        Button {
            visible: !row.here && !row.working
            size: "small"
            symbol: "download"
            text: row.failure !== "" ? "Try again" : "Download"
            enabled: !row.bridge.offline
            busy: row.bridge.busy === "fetch " + row.item
            Accessible.name: "Download " + row.name
            onClicked: row.bridge.fetch(row.item)
        }
    }

    Loader {
        Layout.fillWidth: true
        active: row.working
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
                row.bridge.stop(row.item);
            }
        }
    }

    Problem {
        Layout.fillWidth: true
        visible: row.failure !== ""
        title: "It was not downloaded"
        text: row.failure
    }
}
