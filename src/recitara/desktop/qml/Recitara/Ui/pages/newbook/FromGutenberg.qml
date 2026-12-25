pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The way in for books of Project Gutenberg. Nothing is asked of anybody before the button or Enter.
Rectangle {
    id: way

    required property CatalogueBridge bridge

    readonly property int inset: width < 420 ? Theme.gap5 : Theme.gap6

    implicitHeight: column.implicitHeight + 2 * inset
    color: Theme.page

    ColumnLayout {
        id: column

        x: way.inset
        y: way.inset
        width: parent.width - 2 * way.inset
        spacing: Theme.gap4

        Heading {
            Layout.fillWidth: true
            text: "From Project Gutenberg"
            font: Theme.heading
        }

        Paragraph {
            Layout.fillWidth: true
            text: "More than 75,000 books, nearly all of them free of copyright in the United States. Laws differ elsewhere. Recitara is independent and not affiliated with Project Gutenberg."
            color: Theme.soft
        }

        Paragraph {
            Layout.fillWidth: true
            visible: text !== ""
            text: way.bridge.announcement
        }

        GridLayout {
            Layout.fillWidth: true
            columns: width < 380 ? 1 : 2
            columnSpacing: Theme.gap2
            rowSpacing: Theme.gap2

            SearchField {
                id: search

                Layout.fillWidth: true
                label: "Title or author"
                onEdited: text => way.bridge.write(text)
                onAccepted: way.bridge.search()
                // What was searched for is still there after a look at another page.
                Component.onCompleted: text = way.bridge.query
            }

            Button {
                Layout.alignment: Qt.AlignTop
                Layout.topMargin: parent.columns > 1 ? search.editor.y : 0
                symbol: way.bridge.fetchesFirst ? "download" : ""
                text: way.bridge.fetchesFirst ? "Download and search" : "Search"
                enabled: way.bridge.canSearch
                busy: way.bridge.searching
                onClicked: way.bridge.search()
            }
        }

        Problem {
            Layout.fillWidth: true
            visible: way.bridge.failure !== ""
            title: "This book could not be fetched"
            text: way.bridge.failure
        }

        Problem {
            Layout.fillWidth: true
            visible: way.bridge.searchProblem !== ""
            title: "The catalogue could not be searched"
            text: way.bridge.searchProblem
            action: "Try again"
            onActed: way.bridge.searchAgain()
        }

        Loading {
            visible: way.bridge.searching && results.count === 0
            what: "the catalogue"
        }

        Words {
            Layout.fillWidth: true
            visible: text !== ""
            text: way.bridge.nothingFound
        }

        ColumnLayout {
            Layout.fillWidth: true
            visible: results.count > 0
            spacing: 0

            Repeater {
                id: results

                model: way.bridge.results

                ColumnLayout {
                    id: found

                    required property int number
                    required property string title
                    required property string author

                    Layout.fillWidth: true
                    spacing: Theme.gap3

                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: 1
                        color: Theme.hair
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.bottomMargin: Theme.gap3
                        spacing: Theme.gap4

                        ColumnLayout {
                            spacing: 2

                            Words {
                                Layout.fillWidth: true
                                text: found.title
                                font.family: Theme.uiFamily
                                font.pixelSize: Theme.textM
                                font.weight: Font.Bold
                            }

                            Words {
                                Layout.fillWidth: true
                                visible: text !== ""
                                text: found.author
                                color: Theme.soft
                            }
                        }

                        Button {
                            size: "small"
                            text: "Add"
                            busy: way.bridge.adding === found.number
                            enabled: way.bridge.adding === 0
                            Accessible.name: "Add “" + found.title + "” to the library"
                            onClicked: way.bridge.add(found.number)
                        }
                    }
                }
            }
        }
    }
}
