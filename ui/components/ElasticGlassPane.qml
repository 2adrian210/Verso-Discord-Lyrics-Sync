import QtQuick

GlassPane {
    id: panel
    property real pullX: 0
    property real pullY: 0
    property bool pulling: false
    property bool translatePull: true
    property real pullLimit: 48
    property bool externalMotion: false
    property point pullOrigin: Qt.point(width / 2, height / 2)
    property point transitionFlow: Qt.point(0, 0)
    property real releasePhase: 1
    property point jelly: Qt.point(0, 0)
    property point trailingPull: Qt.point(0, 0)
    property point releasedPull: Qt.point(0, 0)
    property point releasedJelly: Qt.point(0, 0)
    property double releasedAt: 0
    property double motionTick: 0
    property bool returning: false
    readonly property bool jellyEnabled: opticalEnabled && renderActive && !lowCost && AppTheme.stretchGain > 0 && visible
    readonly property point viscousDrag: jellyEnabled ? Qt.point(pullX * 0.85 + transitionFlow.x * AppTheme.stretchGain, pullY * 0.85 + transitionFlow.y * AppTheme.stretchGain) : Qt.point(0, 0)
    readonly property bool viscousActive: jellyEnabled && Math.abs(viscousDrag.x) + Math.abs(viscousDrag.y) + Math.abs(jelly.x) + Math.abs(jelly.y) > 0.025
    readonly property bool moving: pulling || returning || externalMotion || waterActive || viscousActive
    readonly property bool settled: !moving && pullX === 0 && pullY === 0
    followsMovement: moving
    flow: Qt.point(0, 0)

    layer.enabled: viscousActive
    layer.smooth: true
    layer.sourceRect: Qt.rect(-48, -48, width + 96, height + 96)
    layer.effect: ShaderEffect {
        property var source
        property point uSize: Qt.point(panel.width + 96, panel.height + 96)
        property point uPanelSize: Qt.point(panel.width, panel.height)
        property real uPad: 48
        property point uDrag: panel.viscousDrag
        property point uGrip: panel.pullOrigin
        property real uRelease: panel.releasePhase
        property point uJelly: panel.jelly
        vertexShader: "../shaders/viscous-panel.vert.qsb"
        fragmentShader: "../shaders/viscous-panel.frag.qsb"
    }

    function beginPull(point) {
        if (!jellyEnabled) return
        returning = false
        pullOrigin = point
        trailingPull = Qt.point(pullX, pullY)
        releasePhase = 0
        stopWater()
    }
    function rubberBand(distance) {
        return distance * 0.24 / (1 + Math.abs(distance) * 0.24 / Math.max(pullLimit, 1))
    }
    function pullTo(x, y) {
        if (!jellyEnabled) return
        pulling = true
        returning = false
        releasePhase = 0
        pullX = rubberBand(x) * AppTheme.stretchGain
        pullY = rubberBand(y) * AppTheme.stretchGain
    }
    function releasePull() {
        if (!pulling) return
        pulling = false
        if (!jellyEnabled || Math.abs(pullX) + Math.abs(pullY) < 0.025) { resetPull(); return }
        releasedPull = Qt.point(pullX, pullY)
        releasedJelly = jelly
        releasedAt = Date.now()
        returning = true
    }
    function resetPull() {
        returning = false
        pulling = false
        pullX = 0; pullY = 0
        jelly = Qt.point(0, 0)
        trailingPull = Qt.point(0, 0)
        releasedPull = Qt.point(0, 0)
        releasedJelly = Qt.point(0, 0)
        releasePhase = 1
    }
    FrameAnimation {
        running: panel.jellyEnabled && (panel.pulling || panel.returning)
        onRunningChanged: panel.motionTick = Date.now()
        onTriggered: {
            const now = Date.now()
            const dt = Math.min(0.04, Math.max(0.001, (now - panel.motionTick) / 1000))
            panel.motionTick = now
            if (panel.pulling) {
                // The perimeter follows the hand first; the soft body catches up later.
                const follow = 1 - Math.exp(-dt / 0.082)
                panel.trailingPull = Qt.point(panel.trailingPull.x + (panel.pullX - panel.trailingPull.x) * follow,
                                               panel.trailingPull.y + (panel.pullY - panel.trailingPull.y) * follow)
                panel.jelly = Qt.point(Math.max(-7, Math.min(7, (panel.pullX - panel.trailingPull.x) * 0.32)),
                                       Math.max(-7, Math.min(7, (panel.pullY - panel.trailingPull.y) * 0.32)))
            } else {
                const t = (now - panel.releasedAt) / 1000
                if (t >= 0.72) { panel.resetPull(); return }
                // Unequal finite modes make a small recoil, then restore the exact raster.
                const horizontal = Math.exp(-8.6 * t) * (Math.cos(11.7 * t) + 0.735 * Math.sin(11.7 * t))
                const vertical = Math.exp(-9.1 * t) * (Math.cos(10.9 * t) + 0.835 * Math.sin(10.9 * t))
                panel.pullX = panel.releasedPull.x * horizontal
                panel.pullY = panel.releasedPull.y * vertical
                const wobble = Math.exp(-8.5 * t) * Math.sin(14.5 * t)
                panel.jelly = Qt.point(panel.releasedJelly.x * Math.exp(-11 * t) + panel.releasedPull.x * wobble * 0.20,
                                       panel.releasedJelly.y * Math.exp(-12 * t) - panel.releasedPull.y * wobble * 0.16)
                panel.releasePhase = Math.min(1, t / 0.72)
            }
        }
    }
    transform: Translate { x: panel.translatePull ? panel.pullX : 0; y: panel.translatePull ? panel.pullY : 0 }
    onJellyEnabledChanged: if (!jellyEnabled) resetPull()
    onVisibleChanged: {
        if (!visible) { resetPull(); stopWater() }
        else Qt.callLater(updateSourceRect)
    }
}

