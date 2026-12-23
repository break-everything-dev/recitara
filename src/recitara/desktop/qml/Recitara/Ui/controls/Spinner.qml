import QtQuick
import Recitara.Ui

// Something is on its way, and nobody knows how long it takes.
Icon {
    name: "loader-circle"

    RotationAnimator on rotation {
        running: true
        from: 0
        to: 360
        // With reduced motion it only creeps, so that it still differs from a picture.
        duration: Theme.still ? 12000 : 1000
        loops: Animation.Infinite
    }
}
