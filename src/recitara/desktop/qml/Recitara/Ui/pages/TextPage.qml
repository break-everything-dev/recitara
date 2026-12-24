pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The Text page: what will be read, what will not, and the button that starts the first reading.
FocusScope {
    id: page

    required property TextBridge bridge
    required property Navigation navigation

    readonly property int gap: width < 1000 ? Theme.gap5 : Theme.gap6
    readonly property int sideWidth: width < 860 ? 272 : width < 1000 ? 304 : Math.max(304, Math.min(Theme.sized(400), width - Theme.sized(704) - 3 * gap))
    readonly property int sheetWidth: Math.min(Theme.sized(704), width - sideWidth - 3 * gap)
    readonly property int edge: Math.round((width - sheetWidth - sideWidth - gap) / 2)

    Loaded {
        anchors.fill: parent
        of: page.bridge
        what: "the text"

        Scroll {
            id: scroll

            focus: true

            Item {
                width: scroll.width
                height: Math.max(sheet.y + sheet.height, side.start + side.height) + page.gap

                Loader {
                    id: desk

                    active: page.bridge.reading.question.number !== undefined
                    visible: active
                    x: page.edge
                    y: page.gap
                    width: parent.width - 2 * page.edge
                    sourceComponent: QuestionDesk {
                        reading: page.bridge.reading
                    }
                }

                ContentsSheet {
                    id: sheet

                    x: page.edge
                    y: page.gap + (desk.active ? desk.height + page.gap : 0)
                    width: page.sheetWidth
                    bridge: page.bridge
                    navigation: page.navigation
                }

                // It stays in view while the table of contents goes by, if it fits.
                ColumnLayout {
                    id: side

                    readonly property real start: sheet.y
                    readonly property real way: Math.max(0, sheet.height - height)
                    readonly property bool fits: height + 2 * page.gap <= scroll.height

                    x: sheet.x + sheet.width + page.gap
                    y: start + (fits ? Math.max(0, Math.min(way, scroll.contentY + page.gap - start)) : 0)
                    width: page.sideWidth
                    spacing: Theme.gap6

                    Item {
                        Layout.fillWidth: true
                        implicitHeight: promise.implicitHeight

                        Rectangle {
                            width: 4
                            height: parent.height
                            color: Theme.sound
                        }

                        ColumnLayout {
                            id: promise

                            x: Theme.gap4
                            width: parent.width - x
                            spacing: Theme.gap2

                            Heading {
                                Layout.fillWidth: true
                                text: page.bridge.promise
                                tightness: 1.35
                                Accessible.role: Accessible.StaticText
                            }

                            Words {
                                Layout.fillWidth: true
                                visible: text !== ""
                                text: page.bridge.listening
                            }
                        }
                    }

                    ReadingPanel {
                        Layout.fillWidth: true
                        reading: page.bridge.reading
                        navigation: page.navigation
                    }
                }
            }
        }
    }
}
