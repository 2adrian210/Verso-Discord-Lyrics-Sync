import QtQuick
import LiquidGlass

GlassSurface {
    id: root
    radius: 30
    dark: true
    clear: true
    opticalEnabled: backend.liquidGlassEnabled
    renderActive: AppTheme.renderActive
    sampleScale: AppTheme.samplingScale
    reflectionIntensity: AppTheme.reflectionGain
    waveIntensity: AppTheme.waveGain
    lowCost: AppTheme.lightweight
    tintAmount: 0
    tint: AppTheme.glassTint
    backdropColor: "#142334"
    light: pointer.hovered ? Qt.point((pointer.point.position.x / width - 0.5) * 0.9, -0.85 + (pointer.point.position.y / height - 0.5) * 0.35) : Qt.point(-0.35, -0.94)
    HoverHandler { id: pointer }
    Rectangle {
        anchors.fill: parent
        radius: root.radius
        color: AppTheme.surface
        border.color: AppTheme.stroke
        visible: !root.opticalEnabled
    }
    onVisibleChanged: if (visible) Qt.callLater(updateSourceRect)
    Component.onCompleted: Qt.callLater(updateSourceRect)
}
