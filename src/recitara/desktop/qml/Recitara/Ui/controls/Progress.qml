import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// How far something has come. `unknown` while the size of the task is not known.
T.ProgressBar {
    id: control

    required property string label
    property bool unknown: false
    property color color: Theme.go
    property color track: Theme.faint

    implicitWidth: 160
    implicitHeight: 6
    indeterminate: unknown
    Accessible.name: label

    background: Rectangle {
        radius: height / 2
        color: control.track
    }

    contentItem: Item {
        clip: true

        Rectangle {
            id: bar

            height: parent.height
            radius: height / 2
            color: control.color
            width: control.unknown ? parent.width * 0.3 : Math.max(control.position > 0 ? height : 0, parent.width * control.position)

            Behavior on width {
                enabled: !control.unknown
                NumberAnimation {
                    duration: Theme.slow
                }
            }

            SequentialAnimation on x {
                running: control.unknown && !Theme.still && control.visible
                loops: Animation.Infinite
                alwaysRunToEnd: true
                NumberAnimation {
                    from: 0
                    to: control.width * 0.7
                    duration: 1600
                    easing.type: Easing.InOutQuad
                }
                NumberAnimation {
                    from: control.width * 0.7
                    to: 0
                    duration: 1600
                    easing.type: Easing.InOutQuad
                }
            }
        }
    }
}
