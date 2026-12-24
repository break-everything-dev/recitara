pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The spine of the open book, with index tabs for its parts, the work going on, and the way back.
Rectangle {
    id: spine

    required property FrameBridge book
    required property Navigation navigation
    required property Loudspeaker loudspeaker

    readonly property int inset: width < 240 ? Theme.gap4 : Theme.gap5

    color: Theme.cloth
    Accessible.role: Accessible.Pane
    Accessible.name: "Parts of this book"

    Scroll {
        id: scroll

        anchors.fill: parent
        bar.visible: false

        ColumnLayout {
            width: spine.width
            height: Math.max(implicitHeight, spine.height)
            spacing: 0

            Heading {
                Layout.fillWidth: true
                Layout.topMargin: Theme.gap5
                Layout.leftMargin: spine.inset
                Layout.rightMargin: Theme.gap4
                text: spine.book.title
                color: Theme.clothWords
                font: Qt.font({
                    family: Theme.titleFamily,
                    weight: Font.Bold,
                    pixelSize: spine.width < 240 ? 20 : Theme.textXl
                })
                maximumLineCount: 5
                elide: Text.ElideRight
            }

            Words {
                Layout.fillWidth: true
                Layout.topMargin: Theme.gap2
                Layout.leftMargin: spine.inset
                Layout.rightMargin: Theme.gap4
                visible: text !== ""
                text: spine.book.author
                color: Theme.clothSecond
                font: Theme.strong
                maximumLineCount: 2
                elide: Text.ElideRight
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.topMargin: Theme.gap5
                Layout.leftMargin: spine.inset - Theme.gap3
                spacing: 2

                Repeater {
                    id: tabs

                    model: 5

                    SpineTab {
                        required property int index
                        readonly property var about: spine.book.sections[index] ?? ({})

                        Layout.fillWidth: true
                        text: about.label ?? ""
                        status: about.status ?? ""
                        open: about.section !== undefined && spine.navigation.section === about.section
                        onClicked: spine.navigation.openSection(about.section)
                        Keys.onDownPressed: tabs.itemAt(index + 1)?.forceActiveFocus(Qt.TabFocusReason)
                        Keys.onUpPressed: tabs.itemAt(index - 1)?.forceActiveFocus(Qt.TabFocusReason)
                    }
                }
            }

            WorkInHand {
                Layout.fillWidth: true
                Layout.topMargin: Theme.gap5
                Layout.leftMargin: spine.inset - Theme.gap3
                Layout.rightMargin: Theme.gap4 - Theme.gap3
                visible: spine.book.working
                text: spine.book.work
                timeLeft: spine.book.workLeft
                share: spine.book.workShare
                unknown: spine.book.workUnsized
                onClicked: spine.navigation.openSection(spine.book.workSection)
                onStopped: spine.book.stopWork()
            }

            NowPlaying {
                Layout.fillWidth: true
                Layout.topMargin: Theme.gap4
                Layout.leftMargin: spine.inset - Theme.gap3
                visible: spine.loudspeaker.title !== "" && (spine.navigation.section !== "listen" || spine.loudspeaker.book !== spine.navigation.book)
                loudspeaker: spine.loudspeaker
                openBook: spine.navigation.book
                onOpened: spine.navigation.openBook(spine.loudspeaker.book, "listen")
            }

            Item {
                Layout.fillHeight: true
                Layout.minimumHeight: Theme.gap2
            }

            SpineLink {
                Layout.fillWidth: true
                Layout.leftMargin: spine.inset - Theme.gap3
                Layout.rightMargin: Theme.gap4
                symbol: "library-big"
                text: "Library"
                onClicked: spine.navigation.openLibrary()
            }

            SpineLink {
                Layout.fillWidth: true
                Layout.leftMargin: spine.inset - Theme.gap3
                Layout.rightMargin: Theme.gap4
                Layout.topMargin: Theme.gap1
                Layout.bottomMargin: Theme.gap4
                symbol: "settings"
                text: "Settings"
                onClicked: spine.navigation.openSettings()
            }
        }
    }
}
