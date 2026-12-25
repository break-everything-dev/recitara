pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// What a person may choose beyond the few big decisions, in groups that say how they stand. Each
// opens on its own, so that checking can be found without reading through the pauses.
ColumnLayout {
    id: more

    required property BookSettingsBridge bridge

    spacing: Theme.gap4

    Heading {
        Layout.fillWidth: true
        text: "More settings"
    }

    Words {
        Layout.fillWidth: true
        Layout.topMargin: -Theme.gap2
        text: "Most books sound right without them."
        color: Theme.soft
    }

    Repeater {
        model: more.bridge.groups

        Disclosure {
            id: group

            required property var modelData

            Layout.fillWidth: true
            label: modelData.title
            note: more.bridge.notes[modelData.group]
            told: modelData.title + ", " + note

            Loader {
                Layout.fillWidth: true
                Layout.topMargin: Theme.gap2
                Layout.bottomMargin: Theme.gap4
                active: group.open
                sourceComponent: GridLayout {
                    id: grid

                    columns: width < Theme.sized(460) ? 1 : 2
                    columnSpacing: Theme.gap6
                    rowSpacing: Theme.gap5

                    Repeater {
                        model: group.modelData.rows

                        SettingField {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            Layout.alignment: Qt.AlignTop
                            Layout.columnSpan: control === "switch" ? grid.columns : 1
                            bridge: more.bridge
                        }
                    }
                }
            }
        }
    }
}
