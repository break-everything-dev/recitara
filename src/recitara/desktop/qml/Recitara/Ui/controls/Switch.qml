import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import Recitara.Ui

// On or off, at once. The page answers `toggled` by changing `on`.
FocusScope {
    id: field

    required property string label
    property string hint: ""
    property bool on: false

    signal toggled(bool on)

    implicitWidth: row.implicitWidth
    implicitHeight: row.implicitHeight

    RowLayout {
        id: row

        width: parent.width
        spacing: Theme.gap3

        T.Switch {
            id: control

            Layout.alignment: Qt.AlignTop
            implicitWidth: 40
            implicitHeight: 24
            focus: true
            checked: field.on
            hoverEnabled: true
            opacity: enabled ? 1 : 0.5
            Accessible.name: field.label
            Accessible.description: field.hint
            onToggled: {
                const wanted = checked;
                checked = Qt.binding(() => field.on);
                field.toggled(wanted);
            }

            HoverHandler {
                cursorShape: Qt.PointingHandCursor
            }

            indicator: Rectangle {
                width: 40
                height: 24
                radius: 12
                color: control.checked ? Theme.solid : Theme.well
                border.width: Theme.line
                border.color: control.checked ? Theme.solid : control.hovered ? Theme.ink : Theme.edge

                Rectangle {
                    x: control.checked ? 20 : 4
                    anchors.verticalCenter: parent.verticalCenter
                    width: 16
                    height: 16
                    radius: 8
                    color: control.checked ? Theme.solidWords : Theme.soft

                    Behavior on x {
                        NumberAnimation {
                            duration: Theme.quick
                        }
                    }
                }
            }

            FocusRing {
                shown: control.visualFocus
                corner: 12
            }
        }

        ColumnLayout {
            spacing: 2

            Words {
                Layout.fillWidth: true
                Layout.minimumHeight: 24
                verticalAlignment: Text.AlignVCenter
                text: field.label
                font: Theme.strong
                opacity: field.enabled ? 1 : 0.5
                Accessible.ignored: true

                TapHandler {
                    onTapped: field.toggled(!field.on)
                }
            }

            FieldHelp {
                hint: field.hint
            }
        }
    }
}
