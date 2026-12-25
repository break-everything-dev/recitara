pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// All speech engines by family, those that are ready first, and "Choose for me" above them.
ColumnLayout {
    id: list

    required property EngineChoice bridge
    required property Navigation navigation

    // Goes on to the next engine that can be chosen, as arrow keys do among radio buttons.
    function _step(from: Item, by: int) {
        const all = _radios(list);
        const next = all[(all.indexOf(from) + by + all.length) % all.length] as Radio;
        next.forceActiveFocus(Qt.TabFocusReason);
        next.chosen();
    }

    function _radios(item: Item): list<Item> {
        if (item instanceof Radio)
            return item.enabled ? [item] : [];
        return Array.from(item.children).reduce((found, child) => found.concat(_radios(child)), []);
    }

    spacing: Theme.gap5

    Rectangle {
        Layout.fillWidth: true
        implicitHeight: automatic.implicitHeight + 2 * Theme.gap4
        color: automaticRadio.on ? Theme.well : "transparent"

        Rectangle {
            visible: automaticRadio.on
            width: 4
            height: parent.height
            color: Theme.solid
        }

        ColumnLayout {
            id: automatic

            x: Theme.gap4
            y: Theme.gap4
            width: parent.width - 2 * Theme.gap4
            spacing: Theme.gap1

            Radio {
                id: automaticRadio

                text: "Choose for me"
                font: Theme.largeStrong
                on: list.bridge.value === "auto"
                Accessible.description: list.bridge.automatic
                onChosen: list.bridge.choose("auto")
                onStepped: by => list._step(automaticRadio, by)
            }

            Words {
                Layout.fillWidth: true
                Layout.leftMargin: 20 + Theme.gap3
                text: list.bridge.automatic
                color: Theme.soft
            }
        }
    }

    Repeater {
        model: list.bridge.families

        ColumnLayout {
            id: family

            required property var modelData

            Layout.fillWidth: true
            spacing: 0

            Heading {
                Layout.fillWidth: true
                text: family.modelData.title
            }

            Words {
                Layout.fillWidth: true
                Layout.topMargin: Theme.gap1
                Layout.bottomMargin: Theme.gap3
                text: family.modelData.about
                color: Theme.soft
            }

            Repeater {
                model: family.modelData.rows

                EngineRow {
                    id: row

                    Layout.fillWidth: true
                    bridge: list.bridge
                    chosen: list.bridge.value === engine
                    keysAreHere: list.navigation.page === "settings"
                    onStepped: by => list._step(radio, by)
                    onTrialWanted: {
                        list.bridge.trial.open(row.engine);
                        trial.open();
                    }
                    onKeyWanted: list.navigation.openSettings("keys")
                    onRemoved: {
                        removal.engine = row.engine;
                        removal.name = row.name;
                        removal.open();
                    }
                }
            }
        }
    }

    TryEngineDialog {
        id: trial

        trial: list.bridge.trial
    }

    ConfirmDialog {
        id: removal

        property string engine
        property string name

        title: "Remove " + name + "?"
        text: "Its voices are deleted, and the space on the disk is free again. Your recordings stay. A book that uses it can only be recorded further once it is installed again."
        yes: "Remove " + name
        no: "Keep it"
        onAgreed: list.bridge.remove(engine, name)
    }
}
