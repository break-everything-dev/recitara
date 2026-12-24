pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Where the voices come from. It shows the one engine that is used, because the dozen others would
// only be in the way, and all of them once somebody asks. `bridge` is an EngineChoice.
Loaded {
    id: picker

    required property EngineChoice bridge
    required property Navigation navigation
    // Everything is in sight from the start, as in the settings.
    property bool open: false

    of: bridge
    what: "the speech engines"

    ColumnLayout {
        spacing: 0

        Loader {
            Layout.fillWidth: true
            active: !picker.open
            visible: active
            sourceComponent: ChosenEngine {
                engine: picker.bridge.chosen
                onOthersWanted: picker.open = true
            }
        }

        Loader {
            Layout.fillWidth: true
            active: picker.open
            visible: active
            sourceComponent: EngineList {
                bridge: picker.bridge
                navigation: picker.navigation
            }
        }
    }
}
