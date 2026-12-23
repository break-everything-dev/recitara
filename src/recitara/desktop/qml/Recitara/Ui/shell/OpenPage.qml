import QtQuick
import Recitara.Bridge
import Recitara.Ui

// A page that is not about one particular book: the head, and below it content that scrolls.
FocusScope {
    id: page

    required property Navigation navigation
    default property alias content: body.data
    property alias scroll: scroll
    // Pages of text and fields are easier to read when they are not as wide as the window.
    property int widest: Theme.pageWidth

    readonly property int side: width < 1000 ? Theme.gap5 : Theme.gap6

    Scroll {
        id: scroll

        anchors.fill: parent
        focus: true

        Item {
            width: scroll.width
            height: body.y + body.height + Theme.gap8

            TopBar {
                id: bar

                x: (parent.width - width) / 2
                y: Theme.gap5
                width: Math.min(parent.width, Theme.pageWidth) - 2 * page.side
                navigation: page.navigation
            }

            Column {
                id: body

                x: bar.x
                y: bar.y + bar.height + Theme.gap6
                width: Math.min(bar.width, page.widest)
            }
        }
    }
}
