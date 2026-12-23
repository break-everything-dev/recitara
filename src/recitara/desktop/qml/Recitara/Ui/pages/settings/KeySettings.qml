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
