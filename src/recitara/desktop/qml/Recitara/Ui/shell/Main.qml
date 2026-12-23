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

    Shortcut {
        sequences: [StandardKey.Quit, "Ctrl+Q"]
        onActivated: window.app.quit()
    }
    Shortcut {
        sequences: [StandardKey.Close, "Ctrl+W"]
        onActivated: window.app.close()
    }
    Shortcut {
        sequences: [StandardKey.Preferences, "Ctrl+,"]
        onActivated: window.app.navigation.openSettings()
    }
    Shortcut {
        sequences: [StandardKey.New]
        onActivated: window.app.navigation.openNew()
    }
    Shortcut {
        sequences: ["Ctrl+L"]
        onActivated: window.app.navigation.openLibrary()
    }
    Shortcut {
        sequences: [StandardKey.Back]
        onActivated: window.app.navigation.back()
    }
    Shortcut {
        sequences: ["Media Play", "Media Pause", "Ctrl+Space"]
        enabled: window.app.loudspeaker.track !== ""
        onActivated: window.app.loudspeaker.playOrPause()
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

    NoticeStack {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.rightMargin: Theme.gap4
        // Some pages have controls along the lower edge that a notice must not cover.
        anchors.bottomMargin: Theme.gap4 + (window.inBook && window.app.navigation.section === "listen" ? 84 : 0)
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
