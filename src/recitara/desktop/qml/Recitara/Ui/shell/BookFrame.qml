pragma ComponentBehavior: Bound
import QtQuick
import Recitara.Bridge
import Recitara.Ui

// An open book: its spine on the left, and the page that is turned to.
FocusScope {
    id: frame

    required property FrameBridge book
    required property Navigation navigation
    required property Loudspeaker loudspeaker

    readonly property string section: navigation.section

    // Ctrl+1 to Ctrl+5 turn to the parts of the book.
    Repeater {
        model: frame.book.sections

        Item {
            id: tab

            required property int index
            required property var modelData

            Shortcut {
                sequences: ["Ctrl+" + (tab.index + 1)]
                onActivated: frame.navigation.openSection(tab.modelData.section)
            }
        }
    }

    Spine {
        id: spine

        height: parent.height
        width: frame.width < 1100 ? 204 : 248
        book: frame.book
        navigation: frame.navigation
        loudspeaker: frame.loudspeaker
    }

    Loaded {
        anchors.left: spine.right
        anchors.right: parent.right
        height: parent.height
        of: frame.book
        what: "the book"

        Item {
            Loader {
                anchors.fill: parent
                active: frame.section === "text"
                sourceComponent: TextPage {
                    bridge: frame.book.text
                    navigation: frame.navigation
                }
            }

            Loader {
                anchors.fill: parent
                active: frame.section === "cast"
                sourceComponent: CastPage {
                    bridge: frame.book.cast
                    navigation: frame.navigation
                    loudspeaker: frame.loudspeaker
                }
            }

            Loader {
                anchors.fill: parent
                active: frame.section === "script"
                sourceComponent: ScriptPage {
                    bridge: frame.book.script
                    navigation: frame.navigation
                    loudspeaker: frame.loudspeaker
                }
            }

            Loader {
                anchors.fill: parent
                active: frame.section === "make"
                sourceComponent: MakePage {
                    bridge: frame.book.make
                    navigation: frame.navigation
                    loudspeaker: frame.loudspeaker
                }
            }

            Loader {
                anchors.fill: parent
                active: frame.section === "listen"
                sourceComponent: ListenPage {
                    bridge: frame.book.listen
                    navigation: frame.navigation
                    loudspeaker: frame.loudspeaker
                }
            }
        }
    }
}
