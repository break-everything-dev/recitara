pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Whether everything Recitara needs is there, part by part, and the way to where one can do
// something about it.
Loaded {
    id: group

    required property CheckupBridge bridge
    required property Navigation navigation

    of: bridge
    what: "how everything is"

    // The bridge outlives the page, and much can have changed since it was open last.
    Component.onCompleted: if (bridge.ready)
        bridge.look()

    ColumnLayout {
        spacing: Theme.gap4

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.gap4

            Words {
                Layout.fillWidth: true
                text: group.bridge.verdict
                font: Theme.strong
            }

            Button {
                size: "small"
                symbol: "refresh-cw"
                text: "Look again"
                busy: group.bridge.busy === "look"
                onClicked: group.bridge.look()
            }
        }

        Repeater {
            model: group.bridge.rows

            ColumnLayout {
                id: row

                required property string part
                required property string name
                required property string condition
                required property string detail
                required property string way
                required property string group
                required property string notAsked

                Layout.fillWidth: true
                spacing: Theme.gap3
                Accessible.role: Accessible.ListItem
                Accessible.name: name + ": " + detail

                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 1
                    color: Theme.hair
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.gap3

                    Icon {
                        Layout.alignment: Qt.AlignTop
                        name: ({
                                ok: "circle-check",
                                unknown: "circle-dashed",
                                advice: "info",
                                problem: "triangle-exclamation-point"
                            })[row.condition]
                        size: 20
                        color: ({
                                ok: Theme.go,
                                unknown: Theme.soft,
                                advice: Theme.wait,
                                problem: Theme.stop
                            })[row.condition]
                    }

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
                            text: row.detail
                            color: Theme.soft
                        }

                        Button {
                            Layout.topMargin: Theme.gap1
                            visible: row.way !== ""
                            size: "small"
                            text: row.way
                            onClicked: group.navigation.openSettings(row.group)
                        }

                        Button {
                            Layout.topMargin: Theme.gap1
                            visible: row.notAsked !== ""
                            size: "small"
                            text: "Ask " + row.notAsked + " whether it answers"
                            busy: group.bridge.busy === "ask"
                            onClicked: group.bridge.ask()
                        }
                    }
                }
            }
        }
    }
}
