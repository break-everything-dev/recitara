pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Templates as T
import Recitara.Ui

// A button says what it does.
//
// `go` is the green cue light: it makes a sound or sets work going. `solid` is the main action
// of a page that does neither. There is at most one of these two in a group.
T.Button {
    id: control

    // "go", "solid", "outline" or "quiet"
    property string look: "outline"
    // "small", "medium" or "large"
    property string size: "medium"
    property string symbol: ""
    // Waiting for an answer: it keeps its words and cannot be pressed twice.
    property bool busy: false
    property string tip: ""

    readonly property bool filled: look === "go" || look === "solid"
    readonly property color wordColour: look === "go" ? Theme.goWords : look === "solid" ? Theme.solidWords : Theme.ink

    implicitWidth: implicitContentWidth + leftPadding + rightPadding
    implicitHeight: size === "small" ? Theme.controlSmall : size === "large" ? Theme.controlLarge : Theme.control
    horizontalPadding: size === "large" ? Theme.gap5 : look === "quiet" ? 10 : size === "small" ? Theme.gap3 : Theme.gap4
    spacing: Theme.gap2
    enabled: !busy
    hoverEnabled: true
    opacity: enabled || busy ? 1 : 0.5
    font: size === "small" ? Theme.smallStrong : size === "large" ? Theme.largeStrong : Theme.strong
    Accessible.name: text
    Accessible.description: tip

    HoverHandler {
        cursorShape: Qt.PointingHandCursor
    }

    contentItem: Item {
        implicitWidth: row.implicitWidth
        implicitHeight: row.implicitHeight

        Row {
            id: row

            anchors.centerIn: parent
            spacing: control.spacing

            Loader {
                anchors.verticalCenter: parent.verticalCenter
                active: control.busy || control.symbol !== ""
                visible: active
                sourceComponent: control.busy ? turning : still
            }

            Words {
                anchors.verticalCenter: parent.verticalCenter
                visible: text !== ""
                text: control.text
                color: control.wordColour
                font: control.font
                wrapMode: Text.NoWrap
                elide: Text.ElideRight
                Accessible.ignored: true
            }
        }
    }

    Component {
        id: still

        Icon {
            name: control.symbol
            size: Math.round(control.font.pixelSize * 1.125)
            color: control.wordColour
        }
    }

    Component {
        id: turning

        Spinner {
            size: Math.round(control.font.pixelSize * 1.125)
            color: control.wordColour
        }
    }

    background: Rectangle {
        radius: Theme.round
        color: {
            if (control.look === "go")
                return control.hovered || control.down ? Theme.goHover : Theme.go;
            if (control.look === "solid")
                return control.hovered || control.down ? Theme.solidHover : Theme.solid;
            if (control.look === "outline")
                return control.down ? Theme.well : Theme.page;
            return control.down ? Theme.press : control.hovered ? Theme.veil : "transparent";
        }
        border.width: control.look === "outline" ? Theme.line : 0
        border.color: control.hovered ? Theme.ink : Theme.edge

        Behavior on color {
            ColorAnimation {
                duration: Theme.quick
            }
        }
    }

    FocusRing {
        shown: control.visualFocus
    }

    Loader {
        active: control.tip !== "" && control.hovered
        sourceComponent: Tip {
            parent: control
            text: control.tip
            visible: control.hovered && !control.down
        }
    }
}
