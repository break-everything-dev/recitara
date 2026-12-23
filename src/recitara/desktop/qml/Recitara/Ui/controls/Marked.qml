pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Shapes
import Recitara.Bridge
import Recitara.Ui

// A phrase underlined the way its origin demands: solid with a quotation mark, from the book;
// dotted, inferred; double with a pencil, the user's choice; not at all, not stated. Most of what
// we know is inferred, so that stays quiet and the exceptions carry a sign.
Item {
    id: marked

    required property string text
    required property string basis
    property font font: Theme.body
    // What follows without an underline, such as a comma.
    property string after: ""

    readonly property bool signed: basis === "documented" || basis === "user"
    readonly property real under: Math.round(words.baselineOffset + font.pixelSize * 0.28) + 1

    implicitWidth: words.implicitWidth + (signed ? sign.width + 3 : 0) + tail.implicitWidth
    implicitHeight: Math.max(words.implicitHeight, under + 5)
    baselineOffset: words.baselineOffset
    Accessible.role: Accessible.StaticText
    Accessible.name: text + " (" + (Known.labels[basis] ?? "").toLowerCase() + ")" + after

    Words {
        id: words

        text: marked.text
        font: marked.font
        color: marked.basis === "default" ? Theme.soft : Theme.ink
        wrapMode: Text.NoWrap
        Accessible.ignored: true
    }

    Loader {
        id: sign

        active: marked.signed
        x: words.implicitWidth + 2
        y: Math.round(words.baselineOffset - marked.font.pixelSize * 0.72)
        sourceComponent: BasisSign {
            basis: marked.basis
        }
    }

    Words {
        id: tail

        x: parent.width - implicitWidth
        text: marked.after
        font: marked.font
        wrapMode: Text.NoWrap
        Accessible.ignored: true
    }

    Rectangle {
        visible: marked.signed
        y: marked.under
        width: words.implicitWidth
        height: marked.basis === "user" ? 1 : 1.5
        color: Theme.mark
    }

    Rectangle {
        visible: marked.basis === "user"
        y: marked.under + 3
        width: words.implicitWidth
        height: 1
        color: Theme.mark
    }

    Loader {
        active: marked.basis === "inferred"
        y: marked.under
        sourceComponent: dots
    }

    Component {
        id: dots

        Shape {
            width: words.implicitWidth
            height: 2
            preferredRendererType: Shape.CurveRenderer

            ShapePath {
                strokeColor: Theme.mark
                strokeWidth: 2
                fillColor: "transparent"
                strokeStyle: ShapePath.DashLine
                dashPattern: [1, 1]
                capStyle: ShapePath.FlatCap
                startX: 0
                startY: 1

                PathLine {
                    x: words.implicitWidth
                    y: 1
                }
            }
        }
    }
}
