pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// The window: a banner when the service is away, the open page, and the messages in the corner.
Window {
    id: window

    required property WindowBridge app
    readonly property bool inBook: app.navigation.page === "book"

    width: 1280
    height: 820
    minimumWidth: 800
    minimumHeight: 540
    title: app.title
    color: Theme.desk

    // Each key once: where the desktop's own list has the same key, Qt would take the two for a
    // conflict and do nothing.
    Shortcut {
        sequences: ["Ctrl+Q"]
        onActivated: window.app.quit()
    }
    Shortcut {
        sequences: ["Ctrl+W"]
        onActivated: window.app.close()
    }
    Shortcut {
        sequences: ["Ctrl+,"]
        onActivated: window.app.navigation.openSettings()
    }
    Shortcut {
        sequences: ["Ctrl+N"]
        onActivated: window.app.navigation.openNew()
    }
    Shortcut {
        sequences: ["Ctrl+L"]
        onActivated: window.app.navigation.openLibrary()
    }
    Shortcut {
        sequences: ["Alt+Left", "Back"]
        onActivated: window.app.navigation.back()
    }
    Shortcut {
        sequences: ["Media Play", "Media Pause", "Ctrl+Space"]
        enabled: window.app.loudspeaker.track !== ""
        onActivated: window.app.loudspeaker.playOrPause()
    }

    // The button on the side of the mouse.
    TapHandler {
        acceptedButtons: Qt.BackButton
        onTapped: window.app.navigation.back()
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        Banner {
            Layout.fillWidth: true
            text: window.app.banner
            action: window.app.link === "ended" ? "Start it again" : ""
            onActed: window.app.startService()
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            // The shelf stays as it was, scrolled to the same place, while a book is open.
            Loader {
                anchors.fill: parent
                active: window.app.link !== "failed"
                visible: window.app.navigation.page === "library"
                sourceComponent: LibraryPage {
                    bridge: window.app.library
                    newBook: window.app.newBook
                    navigation: window.app.navigation
                }
            }

            Loader {
                anchors.fill: parent
                active: window.app.navigation.page === "new"
                sourceComponent: NewBookPage {
                    bridge: window.app.newBook
                    navigation: window.app.navigation
                }
            }

            Loader {
                anchors.fill: parent
                active: window.app.navigation.page === "settings"
                sourceComponent: SettingsPage {
                    bridge: window.app.settings
                    navigation: window.app.navigation
                }
            }

            Loader {
                anchors.fill: parent
                active: window.inBook && window.app.book !== null
                sourceComponent: BookFrame {
                    book: window.app.book
                    navigation: window.app.navigation
                    loudspeaker: window.app.loudspeaker
                }
            }

            Rectangle {
                anchors.fill: parent
                visible: window.app.link === "failed"
                color: Theme.desk

                Problem {
                    anchors.centerIn: parent
                    width: Math.min(implicitWidth, parent.width - 2 * Theme.gap6)
                    title: "Recitara could not start its background service"
                    text: window.app.linkProblem
                    action: "Try again"
                    onActed: window.app.startService()
                }
            }
        }
    }

    // Where there is no spine to show what plays.
    Rectangle {
        anchors.left: parent.left
        anchors.bottom: parent.bottom
        anchors.margins: Theme.gap4
        width: Math.min(360, nowPlaying.implicitWidth + 2 * Theme.gap2 + Theme.gap3)
        height: Theme.controlLarge
        visible: !window.inBook && window.app.loudspeaker.title !== ""
        radius: Theme.round
        color: Theme.page
        border.width: 1
        border.color: Theme.edge

        NowPlaying {
            id: nowPlaying

            anchors.fill: parent
            anchors.leftMargin: Theme.gap2
            anchors.rightMargin: Theme.gap3
            color: Theme.ink
            loudspeaker: window.app.loudspeaker
            onOpened: window.app.navigation.openBook(window.app.loudspeaker.book, "listen")
        }
    }

    NoticeStack {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.rightMargin: Theme.gap4
        // Some pages have controls along the lower edge that a notice must not cover. Make has them
        // while the window is too small for two columns.
        readonly property string part: window.inBook ? window.app.navigation.section : ""
        readonly property bool barBelow: part === "listen" || (part === "make" && window.width < Theme.sized(860) + 248)
        anchors.bottomMargin: Theme.gap4 + (barBelow ? Theme.sized(84) : 0)
        notices: window.app.notices
    }

    QuitDialog {
        id: quitting

        work: window.app.workInHand
        onBackgroundChosen: window.app.keepInBackground()
        onStopChosen: window.app.stopAndQuit()
    }

    Connections {
        target: window.app

        function onAsk_quit() {
            quitting.open();
        }
    }
}
