pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Recitara.Bridge
import Recitara.Ui

// Shows a page once its data is there, and the truth until then. `of` is the page's bridge.
Item {
    id: holder

    required property Bridge of
    // Completes "Fetching …" and "Could not fetch …".
    required property string what
    default property Component content

    implicitWidth: page.implicitWidth
    implicitHeight: page.active ? page.implicitHeight : waiting.implicitHeight + 2 * Theme.gap5

    Loader {
        id: page

        anchors.fill: parent
        active: holder.of.ready
        sourceComponent: holder.content
    }

    ColumnLayout {
        id: waiting

        visible: !holder.of.ready
        x: Theme.gap6
        y: Theme.gap6
        width: Math.min(parent.width - 2 * Theme.gap6, 640)

        Loading {
            visible: holder.of.problem === ""
            what: holder.what
        }

        Problem {
            Layout.fillWidth: true
            visible: holder.of.problem !== ""
            title: "Could not fetch " + holder.what
            text: holder.of.problem
            action: "Try again"
            onActed: holder.of.reload()
        }
    }
}
