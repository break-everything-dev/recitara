pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// A field for every key. What is saved is never shown, only that there is something.
Loaded {
    id: group

    required property DefaultsBridge bridge

    of: bridge
    what: "your settings"

    ColumnLayout {
        spacing: Theme.gap5

        Paragraph {
            Layout.fillWidth: true
            visible: group.bridge.keyStore !== ""
            text: "They are kept by " + group.bridge.keyStore + "."
            color: Theme.soft
        }

        Paragraph {
            Layout.fillWidth: true
            visible: group.bridge.keysToMove !== ""
            text: "Still in a file that only you can read: " + group.bridge.keysToMove + ". When Recitara starts and " + group.bridge.keyStore + " is unlocked, it takes them there."
        }

        Switch {
            Layout.fillWidth: true
            visible: group.bridge.keyStore === ""
            label: "Keep keys in a file that only you can read"
            hint: "This computer has no credential store that Recitara can use. Whatever runs under your name can read such a file, and so can a backup of it. You can also give a key as an environment variable."
            on: group.bridge.keysInFile
            onToggled: on => group.bridge.agreeToFile(on)
        }

        Repeater {
            model: group.bridge.keys

            KeyField {
                Layout.fillWidth: true
                bridge: group.bridge
                onForgotten: {
                    farewell.key = key;
                    farewell.name = name;
                    farewell.open();
                }
            }
        }

        ConfirmDialog {
            id: farewell

            property string key
            property string name

            title: "Forget the key for " + name + "?"
            text: "Recitara cannot show it to you again. If you have no copy, you need a new one from the service."
            yes: "Forget the key"
            no: "Keep it"
            onAgreed: group.bridge.forgetKey(key)
        }
    }
}
