import QtQuick

// Finite impulses for the scene compositor; input is observed by SurfaceInput.
Item {
    id: waves
    objectName: "sceneTouchWaves"
    property vector4d impulse0: Qt.vector4d(0, 0, 1.5, 0)
    property vector4d impulse1: Qt.vector4d(0, 0, 1.5, 0)
    property vector4d impulse2: Qt.vector4d(0, 0, 1.5, 0)
    property double started0: 0
    property double started1: 0
    property double started2: 0
    property int nextSlot: 0
    readonly property bool active: enabled && visible &&
        ((impulse0.w > 0 && impulse0.z < 1.5) ||
         (impulse1.w > 0 && impulse1.z < 1.5) ||
         (impulse2.w > 0 && impulse2.z < 1.5))

    function disturb(point) {
        if (!enabled || !visible) return
        const impulse = Qt.vector4d(point.x, point.y, 0, 1)
        const now = Date.now()
        if (nextSlot === 0) { impulse0 = impulse; started0 = now }
        else if (nextSlot === 1) { impulse1 = impulse; started1 = now }
        else { impulse2 = impulse; started2 = now }
        nextSlot = (nextSlot + 1) % 3
    }
    function clear() {
        impulse0 = Qt.vector4d(0, 0, 1.5, 0)
        impulse1 = Qt.vector4d(0, 0, 1.5, 0)
        impulse2 = Qt.vector4d(0, 0, 1.5, 0)
    }

    FrameAnimation {
        running: waves.active
        onTriggered: {
            const now = Date.now()
            if (waves.impulse0.z < 1.5) waves.impulse0 = Qt.vector4d(waves.impulse0.x, waves.impulse0.y, Math.min(1.5, (now - waves.started0) / 1000), waves.impulse0.w)
            if (waves.impulse1.z < 1.5) waves.impulse1 = Qt.vector4d(waves.impulse1.x, waves.impulse1.y, Math.min(1.5, (now - waves.started1) / 1000), waves.impulse1.w)
            if (waves.impulse2.z < 1.5) waves.impulse2 = Qt.vector4d(waves.impulse2.x, waves.impulse2.y, Math.min(1.5, (now - waves.started2) / 1000), waves.impulse2.w)
        }
    }
    onEnabledChanged: if (!enabled) clear()
    onVisibleChanged: if (!visible) clear()
}
