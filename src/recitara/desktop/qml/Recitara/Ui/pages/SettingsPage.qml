pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Everything that can be set, in groups: a list on the left, the open group on the right. It takes
// effect at once, so there is no button to save it all.
FocusScope {
    id: page

    required property SettingsBridge bridge
    required property Navigation navigation

    readonly property bool narrow: width < 1000
    readonly property int side: narrow ? Theme.gap5 : Theme.gap6
    readonly property var open: Array.from(bridge.groups).find(group => group.group === bridge.group)

    TopBar {
        id: head

        x: (parent.width - width) / 2
        y: Theme.gap5
        width: Math.min(parent.width, Theme.pageWidth) - 2 * page.side
        navigation: page.navigation
    }

    // It scrolls, too: in a small window with large letters there is no room for all of them.
    Scroll {
        id: tabs

        x: head.x
        y: head.y + head.height
        width: page.narrow ? 176 : 224
        height: page.height - y
        bar.visible: false

        Column {
            topPadding: Theme.gap5
            bottomPadding: Theme.gap5
            width: tabs.width
            spacing: 2

            Heading {
                width: parent.width
                level: 1
                text: "Settings"
            }

            Item {
                width: 1
                height: Theme.gap3
            }

            Repeater {
                model: page.bridge.groups

                SettingsTab {
                    required property var modelData

                    width: tabs.width
                    label: modelData.label
                    symbol: modelData.symbol
                    current: modelData.group === page.bridge.group
                    reachable: current
                    focus: current
                    onClicked: page.bridge.openGroup(modelData.group)
                    onArrived: page.bridge.openGroup(modelData.group)
                }
            }
        }
    }

    Scroll {
        id: scroll

        x: tabs.x + tabs.width + page.side
        y: head.y + head.height
        width: page.width - x
        height: page.height - y

        Item {
            width: Math.min(scroll.width - page.side, 760)
            height: sheet.y + sheet.height + Theme.gap6

            Rectangle {
                id: sheet

                readonly property int inset: page.narrow ? Theme.gap5 : Theme.gap6

                y: Theme.gap5
                width: parent.width
                height: column.implicitHeight + 2 * inset
                color: Theme.page

                ColumnLayout {
                    id: column

                    x: sheet.inset
                    y: sheet.inset
                    width: parent.width - 2 * sheet.inset
                    spacing: Theme.gap5

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: Theme.gap2

                        Heading {
                            Layout.fillWidth: true
                            text: page.open.title
                            font: Theme.heading
                        }

                        Paragraph {
                            Layout.fillWidth: true
                            visible: text !== ""
                            text: page.open.about
                            color: Theme.soft
                        }
                    }

                    Loader {
                        Layout.fillWidth: true
                        sourceComponent: ({
                                appearance: appearance,
                                window: behaviour,
                                voices: voices,
                                reading: reading,
                                keys: keys,
                                sounds: sounds,
                                internet: internet,
                                work: work,
                                checkup: checkup,
                                about: about
                            })[page.bridge.group]
                        onLoaded: scroll.toTop()
                    }
                }
            }
        }
    }

    Component {
        id: appearance

        AppearanceSettings {
            bridge: page.bridge
        }
    }

    Component {
        id: behaviour

        WindowSettings {
            bridge: page.bridge
        }
    }

    Component {
        id: voices

        EnginePicker {
            open: true
            bridge: page.bridge.defaults.engine
            navigation: page.navigation
        }
    }

    Component {
        id: reading

        ModelPicker {
            bridge: page.bridge.defaults.model
            navigation: page.navigation
        }
    }

    Component {
        id: keys

        KeySettings {
            bridge: page.bridge.defaults
        }
    }

    Component {
        id: sounds

        SoundSettings {
            bridge: page.bridge.defaults
        }
    }

    Component {
        id: internet

        InternetSettings {
            bridge: page.bridge.internet
        }
    }

    Component {
        id: work

        WorkSettings {
            bridge: page.bridge.work
        }
    }

    Component {
        id: checkup

        CheckupSettings {
            bridge: page.bridge.checkup
            navigation: page.navigation
        }
    }

    Component {
        id: about

        AboutSettings {
            bridge: page.bridge.about
        }
    }
}
