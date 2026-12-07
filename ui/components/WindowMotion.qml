import QtQuick
import QtQuick.Window

Item {
    id: motion
    objectName: "windowLiquidMotion"
    property Window targetWindow
    property var pointerState
    property bool effectsEnabled: true
    property bool tracking: false
    property real bendX: 0
    property real bendY: 0
    property point previousPosition: Qt.point(0, 0)
    property double previousTime: 0
    property double movedAt: 0
    property real waterPhase: 0
    property real waterEnergy: 0
    property point waterDirection: Qt.point(1, 0)
    property point dragLag: Qt.point(0, 0)
    property point grip: Qt.point(0.5, 0.055)
    property point targetLag: Qt.point(0, 0)
    property point leadingLag: Qt.point(0, 0)
    property point bodyVelocity: Qt.point(0, 0)
    property point releasedLag: Qt.point(0, 0)
    property double waterTick: 0
    property double waterStartedAt: 0
    property double waterReleasedAt: 0
    property real releaseEnergy: 0
    property bool waterReleasing: false
    readonly property bool waterActive: waterReleasing || Math.abs(dragLag.x) + Math.abs(dragLag.y) + Math.abs(targetLag.x) + Math.abs(targetLag.y) + Math.abs(leadingLag.x) + Math.abs(leadingLag.y) > 0.025
    readonly property bool moving: tracking || waterActive

    function beginDrag(point) {
        if (!effectsEnabled || !targetWindow || targetWindow.visibility !== Window.Windowed) return
        previousPosition = Qt.point(targetWindow.x, targetWindow.y)
        previousTime = Date.now()
        movedAt = previousTime
        grip = point ? Qt.point(Math.max(0.03, Math.min(0.97, point.x)), Math.max(0.02, Math.min(0.98, point.y))) : Qt.point(0.5, 0.055)
        tracking = true
    }
    function impulse(x, y) {
        if (!effectsEnabled) return
        const length = Math.sqrt(x * x + y * y)
        if (length < 0.03) return
        if (!waterActive) { waterPhase = 0; waterStartedAt = Date.now() }
        const amount = Math.min(36, length * 2.8)
        targetLag = Qt.point(x / length * amount, y / length * amount)
        movedAt = Date.now()
        waterReleasing = false
    }
    function samplePosition() {
        if (!tracking || !targetWindow) return
        const now = Date.now()
        const dt = Math.max(8, now - previousTime)
        impulse((targetWindow.x - previousPosition.x) * 7 / dt, (targetWindow.y - previousPosition.y) * 7 / dt)
        previousPosition = Qt.point(targetWindow.x, targetWindow.y)
        previousTime = now
    }
    function finishDrag() {
        tracking = false
        fadeWater()
    }
    function resetMotion() {
        tracking = false
        targetLag = Qt.point(0, 0); leadingLag = Qt.point(0, 0); dragLag = Qt.point(0, 0)
        bodyVelocity = Qt.point(0, 0); releasedLag = Qt.point(0, 0)
        bendX = 0; bendY = 0; waterEnergy = 0; waterPhase = 0
        releaseEnergy = 0; waterReleasing = false
    }
    onEffectsEnabledChanged: if (!effectsEnabled) resetMotion()
    function fadeWater() {
        if (waterReleasing) return
        targetLag = Qt.point(0, 0)
        if (!effectsEnabled || Math.abs(dragLag.x) + Math.abs(dragLag.y) < 0.025) {
            leadingLag = Qt.point(0, 0); dragLag = Qt.point(0, 0); bodyVelocity = Qt.point(0, 0)
            waterEnergy = 0; bendX = 0; bendY = 0
            return
        }
        releasedLag = dragLag
        releaseEnergy = waterEnergy
        waterReleasedAt = Date.now()
        waterReleasing = true
    }
    FrameAnimation {
        running: motion.effectsEnabled && motion.waterActive
        onRunningChanged: motion.waterTick = Date.now()
        onTriggered: {
            const now = Date.now()
            const dt = Math.min(0.035, Math.max(0.001, (now - motion.waterTick) / 1000))
            motion.waterTick = now
            motion.waterPhase = Math.max(0, (now - motion.waterStartedAt) / 1000)
            if (!motion.waterReleasing && now - motion.movedAt > 95) motion.fadeWater()
            if (motion.waterReleasing) {
                const t = (now - motion.waterReleasedAt) / 1000
                if (t >= 0.78) {
                    // Finish exactly; neither a timer nor a residual shader stays alive.
                    motion.targetLag = Qt.point(0, 0); motion.leadingLag = Qt.point(0, 0)
                    motion.dragLag = Qt.point(0, 0); motion.bodyVelocity = Qt.point(0, 0)
                    motion.waterEnergy = 0; motion.bendX = 0; motion.bendY = 0
                    motion.waterReleasing = false
                    return
                }
                const x = Math.exp(-8.2 * t) * (Math.cos(11.1 * t) + 0.739 * Math.sin(11.1 * t))
                const y = Math.exp(-8.8 * t) * (Math.cos(10.4 * t) + 0.846 * Math.sin(10.4 * t))
                motion.dragLag = Qt.point(motion.releasedLag.x * x, motion.releasedLag.y * y)
                motion.leadingLag = motion.dragLag
                motion.bodyVelocity = Qt.point(0, 0)
            } else {
                // A quick gripped edge and a heavier spring body give drag reversal
                // its elastic compression. There are no drag-generated touch rings.
                const follow = 1 - Math.exp(-dt / 0.044)
                motion.leadingLag = Qt.point(motion.leadingLag.x + (motion.targetLag.x - motion.leadingLag.x) * follow,
                                             motion.leadingLag.y + (motion.targetLag.y - motion.leadingLag.y) * follow)
                let x = motion.dragLag.x, y = motion.dragLag.y
                let vx = motion.bodyVelocity.x, vy = motion.bodyVelocity.y
                const h = dt * 0.5
                for (let i = 0; i < 2; ++i) {
                    vx += ((motion.leadingLag.x - x) * 340 - vx * 24) * h
                    vy += ((motion.leadingLag.y - y) * 302 - vy * 24) * h
                    x += vx * h; y += vy * h
                }
                motion.dragLag = Qt.point(Math.max(-36, Math.min(36, x)), Math.max(-36, Math.min(36, y)))
                motion.bodyVelocity = Qt.point(vx, vy)
            }
            const length = Math.sqrt(motion.dragLag.x * motion.dragLag.x + motion.dragLag.y * motion.dragLag.y)
            motion.waterEnergy = Math.min(1, length / 24)
            if (length > 0.08) motion.waterDirection = Qt.point(motion.dragLag.x / length, motion.dragLag.y / length)
            motion.bendX = motion.dragLag.x * 0.22
            motion.bendY = motion.dragLag.y * 0.22
        }
    }
    Timer {
        interval: 24; repeat: true; running: motion.effectsEnabled && motion.tracking
        onTriggered: if (!motion.pointerState || !motion.pointerState.primaryPointerPressed()) motion.finishDrag()
    }
    Connections {
        target: motion.targetWindow
        function onXChanged() { motion.samplePosition() }
        function onYChanged() { motion.samplePosition() }
        function onVisibilityChanged() { if (motion.targetWindow.visibility !== Window.Windowed) motion.finishDrag() }
    }
}

