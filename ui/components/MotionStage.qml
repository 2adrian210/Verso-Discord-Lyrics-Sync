import QtQuick

Item {
    id: stage
    property bool shown: false
    property int direction: 1
    property int arrivalDirection: 1
    property int entryDelay: 0
    property Item surface
    property real presence: shown ? 1 : 0
    property real arrival: shown ? 1 : 0
    readonly property bool jellyEnabled: AppTheme.motionEnabled && AppTheme.stretchGain > 0
    readonly property bool moving: fade.running || arrivalAnimation.running
    readonly property real remainder: jellyEnabled ? 1 - arrival : 0
    opacity: Math.max(0, Math.min(1, presence))
    visible: shown || presence > 0.001
    enabled: shown
    Behavior on presence {
        enabled: AppTheme.motionEnabled
        SequentialAnimation {
            id: fade
            PauseAnimation { duration: stage.shown ? stage.entryDelay : 0 }
            NumberAnimation { duration: stage.shown ? 240 : 150; easing.type: Easing.OutCubic }
        }
    }
    Behavior on arrival {
        enabled: stage.jellyEnabled
        SequentialAnimation {
            id: arrivalAnimation
            PauseAnimation { duration: stage.shown ? stage.entryDelay : 0 }
            NumberAnimation { duration: stage.shown ? 420 : 190; easing.type: Easing.OutBack; easing.overshoot: 0.72 }
        }
    }
    transform: [
        Translate { x: (stage.shown ? stage.arrivalDirection : -stage.direction) * stage.remainder * 20; y: stage.remainder * 12 },
        Scale {
            origin.x: stage.width * (stage.arrivalDirection > 0 ? 0.38 : 0.62)
            origin.y: stage.height * 0.34
            xScale: 1 - stage.remainder * 0.034
            yScale: 1 + stage.remainder * 0.021
        }
    ]
    function updateFlow() {
        if (surface) surface.transitionFlow = Qt.point(remainder * arrivalDirection * 12, remainder * 7)
    }
    onShownChanged: if (shown) arrivalDirection = direction
    onRemainderChanged: updateFlow()
    onSurfaceChanged: updateFlow()
    onVisibleChanged: if (!visible) arrivalAnimation.complete()
    Connections {
        target: AppTheme
        function onMotionEnabledChanged() {
            if (!AppTheme.motionEnabled) { fade.complete(); arrivalAnimation.complete() }
        }
        function onStretchGainChanged() { if (AppTheme.stretchGain <= 0) arrivalAnimation.complete() }
    }
}

