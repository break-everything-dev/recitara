pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Shows a page once its data is there, and the truth until then. `of` is the page's bridge.
Item {
    id: loaded

    required property Bridge of
    // Completes "Fetching …" and "Could not fetch …".
    required property string what
    default property Component content

    implicitWidth: page.implicitWidth
    implicitHeight: page.active ? page.implicitHeight : state.implicitHeight + 2 * Theme.gap5

    Loader {
        id: page

        anchors.fill: parent
        active: loaded.of.ready
        sourceComponent: loaded.content
    }

    ColumnLayout {
        id: state

        visible: !loaded.of.ready
        x: Theme.gap6
        y: Theme.gap6
        width: Math.min(parent.width - 2 * Theme.gap6, 640)

        Loading {
            visible: loaded.of.problem === ""
            what: loaded.what
        }

        Problem {
            Layout.fillWidth: true
            visible: loaded.of.problem !== ""
            title: "Could not fetch " + loaded.what
            text: loaded.of.problem
            action: "Try again"
            onActed: loaded.of.reload()
        }
    }
}
